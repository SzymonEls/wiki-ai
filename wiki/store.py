"""
Magazyn: foldery, strony i pliki z pełną historią. Jedyne miejsce, które
dotyka bazy - strona WWW, API i MCP wołają te same funkcje.

Wszystko jest węzłem (`nodes`) w jednym drzewie. Treść żyje w `versions`:
strona trzyma tekst, plik - skrót SHA-256 zawartości leżącej w `blobs/`.
"""

import hashlib
import json
import mimetypes
import os
import re
import sqlite3
import tempfile
import unicodedata
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS nodes (
    id INTEGER PRIMARY KEY,
    parent_id INTEGER REFERENCES nodes(id),
    kind TEXT NOT NULL CHECK (kind IN ('folder', 'page', 'file')),
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '[]',
    rev INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    updated_by TEXT NOT NULL,
    trashed_at TEXT,
    trash_root INTEGER
);
CREATE UNIQUE INDEX IF NOT EXISTS one_name_per_folder
    ON nodes (COALESCE(parent_id, 0), name) WHERE trashed_at IS NULL;
CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY,
    node_id INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    number INTEGER NOT NULL,
    body TEXT,
    sha TEXT,
    size INTEGER NOT NULL,
    mime TEXT NOT NULL,
    author TEXT NOT NULL,
    started_at TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (node_id, number)
);
CREATE TABLE IF NOT EXISTS links (
    node_id INTEGER NOT NULL REFERENCES nodes(id) ON DELETE CASCADE,
    target TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS links_by_target ON links (target);
CREATE TABLE IF NOT EXISTS tokens (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE,
    hash TEXT NOT NULL UNIQUE,
    scope_id INTEGER REFERENCES nodes(id) ON DELETE CASCADE,
    can_write INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    last_used_at TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS login_failures (ip TEXT NOT NULL, at TEXT NOT NULL);
CREATE VIRTUAL TABLE IF NOT EXISTS search USING fts5(name, tags, description, body);
"""

OWNER = "Ty"
# Autozapis nie robi wersji co sekundę: kolejne zapisy właściciela w tym oknie
# trafiają do jednej wersji, o ile nikt inny nie pisał pomiędzy.
AUTOSAVE_WINDOW = timedelta(minutes=10)
MAX_INDEXED_TEXT = 1_000_000
LINK = re.compile(r"\[\[([^\[\]|#]+)(?:#[^\[\]|]*)?(?:\|[^\[\]]*)?\]\]")


def long_pdf():
    """Od ilu stron PDF jest za długi, by wczytywać go razem z folderem."""
    return int(os.environ.get("WIKI_LONG_PDF") or 40)


class WikiError(Exception):
    def __init__(self, message, status=400, **extra):
        super().__init__(message)
        self.status = status
        self.extra = extra


@dataclass(frozen=True)
class Access:
    """Kto pyta i co mu wolno. scope_id None = całe drzewo."""

    author: str = OWNER
    scope_id: int | None = None
    can_write: bool = True


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def fold(text):
    """Bez wielkości liter i polskich znaków. Zachowuje długość, więc pozycje
    znalezione w wyniku pasują do oryginału."""
    out = []
    for char in text:
        if char in "łŁ":
            out.append("l")
        elif char < "\x80":
            out.append(char.lower())
        else:
            out.append((unicodedata.normalize("NFD", char)[0].lower() or char)[0])
    return "".join(out)


def clean_name(name):
    # macOS podaje nazwy plików w NFD ("ł" zostaje, ale "ó" to dwa znaki).
    name = unicodedata.normalize("NFC", str(name or "")).strip()
    if not name or name in (".", "..") or len(name) > 200:
        raise WikiError("Nazwa musi mieć od 1 do 200 znaków.")
    if "/" in name or any(ord(c) < 32 for c in name):
        raise WikiError("Nazwa nie może zawierać ukośnika ani znaków sterujących.")
    return name


def split_path(path):
    return [clean_name(part) for part in str(path or "").split("/") if part.strip()]


def clean_tags(tags):
    if not isinstance(tags, list):
        raise WikiError("Tagi muszą być listą.")
    seen = {}
    for tag in tags:
        tag = unicodedata.normalize("NFC", str(tag)).strip().lstrip("#")[:50]
        if tag:
            seen.setdefault(fold(tag), tag)
    return list(seen.values())


def stem(word):
    """Obcięcie końcówki zamiast odmiany: "macierzami" i "macierzy" → "macierz"."""
    if word.isascii() and any(c.isdigit() for c in word):
        return word
    return word[: max(4, len(word) - (3 if len(word) > 8 else 2 if len(word) > 6 else 1))]


class Store:
    def __init__(self, data_dir):
        self.dir = Path(data_dir)
        self.blobs = self.dir / "blobs"
        self.blobs.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(self.dir / "wiki.db", timeout=15, isolation_level=None)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA foreign_keys = ON")

    def init(self):
        self.db.execute("PRAGMA journal_mode = WAL")
        self.db.executescript(SCHEMA)
        # Zmiana progu (albo wdrożenie tej funkcji) wymaga ponownego zaindeksowania PDF-ów.
        rule = f"1:{long_pdf()}"
        if self.setting("pdf_index") != rule:
            with self.write():
                for row in self.db.execute("SELECT id FROM nodes WHERE kind = 'file' AND lower(name) LIKE '%.pdf'").fetchall():
                    self._index(row["id"])
                self.setting("pdf_index", rule)

    def close(self):
        self.db.close()

    @contextmanager
    def write(self):
        if self.db.in_transaction:
            yield
            return
        self.db.execute("BEGIN IMMEDIATE")
        try:
            yield
        except BaseException:
            self.db.execute("ROLLBACK")
            raise
        self.db.execute("COMMIT")

    # ---------- odczyt drzewa ----------

    def _row(self, node_id):
        return self.db.execute("SELECT * FROM nodes WHERE id = ?", (node_id,)).fetchone()

    def ancestors(self, node_id):
        """Od korzenia do samego węzła."""
        chain = []
        while node_id is not None:
            row = self._row(node_id)
            if row is None:
                break
            chain.append(row)
            node_id = row["parent_id"]
        return chain[::-1]

    def path(self, node_id):
        return "/".join(row["name"] for row in self.ancestors(node_id))

    def in_scope(self, node_id, access):
        if access.scope_id is None:
            return True
        return any(row["id"] == access.scope_id for row in self.ancestors(node_id))

    def get(self, node_id, access=Access(), trashed=False):
        row = self._row(node_id)
        if row is None or bool(row["trashed_at"]) != trashed or not self.in_scope(node_id, access):
            raise WikiError("Nie ma takiego elementu.", 404)
        return row

    def find(self, path, access=Access()):
        """Węzeł pod ścieżką; None dla korzenia."""
        node, parent_id = None, None
        for part in split_path(path):
            node = self.child(parent_id, part)
            if node is None:
                raise WikiError(f"Nie ma ścieżki „{path}”.", 404)
            parent_id = node["id"]
        if node is not None and not self.in_scope(node["id"], access):
            raise WikiError(f"Nie ma ścieżki „{path}”.", 404)
        return node

    def child(self, parent_id, name):
        return self.db.execute(
            "SELECT * FROM nodes WHERE COALESCE(parent_id, 0) = ? AND name = ? AND trashed_at IS NULL",
            (parent_id or 0, name),
        ).fetchone()

    def children(self, parent_id):
        rows = self.db.execute(
            "SELECT * FROM nodes WHERE COALESCE(parent_id, 0) = ? AND trashed_at IS NULL", (parent_id or 0,)
        ).fetchall()
        return sorted(rows, key=lambda r: (r["kind"] != "folder", natural(r["name"])))

    def tree(self):
        rows = self.db.execute(
            """SELECT n.*, v.size, v.mime FROM nodes n
               LEFT JOIN versions v ON v.id = (SELECT id FROM versions WHERE node_id = n.id ORDER BY number DESC LIMIT 1)
               WHERE n.trashed_at IS NULL"""
        ).fetchall()
        return [self.brief(r) for r in sorted(rows, key=lambda r: (r["kind"] != "folder", natural(r["name"])))]

    @staticmethod
    def brief(row):
        data = {k: row[k] for k in ("id", "parent_id", "kind", "name", "description", "rev", "updated_at", "updated_by")}
        data["tags"] = json.loads(row["tags"])
        for key in ("size", "mime"):
            if key in row.keys():
                data[key] = row[key]
        return data

    def current(self, node_id, number=None):
        if number is None:
            return self.db.execute(
                "SELECT * FROM versions WHERE node_id = ? ORDER BY number DESC LIMIT 1", (node_id,)
            ).fetchone()
        row = self.db.execute(
            "SELECT * FROM versions WHERE node_id = ? AND number = ?", (node_id, number)
        ).fetchone()
        if row is None:
            raise WikiError("Nie ma takiej wersji.", 404)
        return row

    def versions(self, node_id):
        return [
            {k: r[k] for k in ("number", "size", "mime", "author", "created_at")}
            for r in self.db.execute("SELECT * FROM versions WHERE node_id = ? ORDER BY number DESC", (node_id,))
        ]

    def blob_path(self, sha):
        return self.blobs / sha[:2] / sha

    def text_of(self, version):
        """Tekst strony albo pliku tekstowego; None, gdy to plik binarny."""
        if version is None:
            return None
        if version["body"] is not None:
            return version["body"]
        if version["size"] > MAX_INDEXED_TEXT:
            return None
        data = self.blob_path(version["sha"]).read_bytes()
        if b"\0" in data or data.startswith(b"%PDF-"):
            return None
        try:
            return data.decode("utf-8")
        except UnicodeDecodeError:
            return None

    def backlinks(self, node_id, access=Access()):
        node = self._row(node_id)
        path = self.path(node_id)
        targets = {fold(path), fold(node["name"]), fold(re.sub(r"\.md$", "", node["name"]))}
        marks = ",".join("?" * len(targets))
        rows = self.db.execute(
            f"""SELECT DISTINCT n.* FROM links l JOIN nodes n ON n.id = l.node_id
                WHERE l.target IN ({marks}) AND n.trashed_at IS NULL AND n.id != ? ORDER BY n.name""",
            (*targets, node_id),
        ).fetchall()
        return [{"id": r["id"], "name": r["name"], "path": self.path(r["id"])} for r in rows if self.in_scope(r["id"], access)]

    # ---------- zapis ----------

    def _may_write(self, access, parent_id):
        if not access.can_write:
            raise WikiError("Ten dostęp jest tylko do odczytu.", 403)
        if parent_id is None:
            if access.scope_id is not None:
                raise WikiError("Ten dostęp nie obejmuje tego folderu.", 403)
            return
        parent = self.get(parent_id, access)
        if parent["kind"] != "folder":
            raise WikiError(f"„{parent['name']}” nie jest folderem.")

    def ensure_folder(self, path, access=Access()):
        parent_id = None
        with self.write():
            for part in split_path(path):
                node = self.child(parent_id, part)
                if node is None:
                    node = self._insert(parent_id, "folder", part, access)
                elif node["kind"] != "folder":
                    raise WikiError(f"„{self.path(node['id'])}” nie jest folderem.")
                parent_id = node["id"]
            self._may_write(access, parent_id)
        return parent_id

    def _insert(self, parent_id, kind, name, access):
        self._may_write(access, parent_id)
        name = clean_name(name)
        if self.child(parent_id, name):
            raise WikiError(f"W tym folderze jest już „{name}”.", 409)
        stamp = now()
        cursor = self.db.execute(
            "INSERT INTO nodes (parent_id, kind, name, created_at, updated_at, updated_by) VALUES (?,?,?,?,?,?)",
            (parent_id, kind, name, stamp, stamp, access.author),
        )
        self._index(cursor.lastrowid)
        return self._row(cursor.lastrowid)

    def create_folder(self, parent_id, name, access=Access()):
        with self.write():
            return self._insert(parent_id, "folder", name, access)

    def create_page(self, parent_id, name, body="", access=Access()):
        with self.write():
            node = self._insert(parent_id, "page", name, access)
            self._add_version(node["id"], access, body=body)
            return self._row(node["id"])

    def write_page(self, node_id, body, rev, access=Access()):
        """Zapis całej treści. rev to wersja, którą piszący widział."""
        with self.write():
            node = self.get(node_id, access)
            self._may_write(access, node["parent_id"])
            if node["kind"] == "folder":
                raise WikiError("Folder nie ma treści.")
            if rev != node["rev"]:
                raise WikiError(
                    "Treść zmieniła się od ostatniego odczytu. Przeczytaj ją ponownie i dopiero zapisz.",
                    409, rev=node["rev"], updated_by=node["updated_by"],
                )
            last = self.current(node_id)
            if self.text_of(last) == body:
                return node
            if node["kind"] == "file":
                if self.text_of(last) is None:
                    raise WikiError("To plik binarny, nie da się go edytować jako tekst.")
                self._add_blob_version(node_id, body.encode(), node["name"], access, typing=True)
            else:
                self._add_version(node_id, access, body=body, typing=True)
            return self._row(node_id)

    def save_file(self, parent_id, name, data, access=Access()):
        """Nowy plik albo nowa wersja istniejącego. Zwraca (węzeł, co się stało)."""
        with self.write():
            name = clean_name(name)
            self._may_write(access, parent_id)
            node = self.child(parent_id, name)
            if node is not None and node["kind"] != "file":
                raise WikiError(f"„{name}” już istnieje i nie jest plikiem.", 409)
            if node is None:
                node = self._insert(parent_id, "file", name, access)
                outcome = "created"
            elif self.current(node["id"])["sha"] == hashlib.sha256(data).hexdigest():
                return node, "unchanged"
            else:
                outcome = "updated"
            self._add_blob_version(node["id"], data, name, access)
            return self._row(node["id"]), outcome

    def _add_blob_version(self, node_id, data, name, access, typing=False):
        sha = hashlib.sha256(data).hexdigest()
        target = self.blob_path(sha)
        if not target.exists():
            target.parent.mkdir(exist_ok=True)
            handle, temp = tempfile.mkstemp(dir=target.parent)
            with os.fdopen(handle, "wb") as out:
                out.write(data)
            os.replace(temp, target)
        self._add_version(node_id, access, sha=sha, size=len(data), mime=guess_mime(name), typing=typing)

    def _add_version(self, node_id, access, body=None, sha=None, size=None, mime="text/markdown", typing=False):
        stamp = now()
        last = self.current(node_id)
        size = len(body.encode()) if body is not None else size
        fresh = (datetime.now(timezone.utc) - AUTOSAVE_WINDOW).isoformat()
        if typing and last and access.author == OWNER == last["author"] and last["started_at"] > fresh:
            self.db.execute(
                "UPDATE versions SET body = ?, sha = ?, size = ?, mime = ?, created_at = ? WHERE id = ?",
                (body, sha, size, mime, stamp, last["id"]),
            )
            if last["sha"] and last["sha"] != sha:
                self._drop_blob(last["sha"])
        else:
            self.db.execute(
                """INSERT INTO versions (node_id, number, body, sha, size, mime, author, started_at, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (node_id, last["number"] + 1 if last else 1, body, sha, size, mime, access.author, stamp, stamp),
            )
        self._touch(node_id, access)

    def _touch(self, node_id, access):
        self.db.execute(
            "UPDATE nodes SET rev = rev + 1, updated_at = ?, updated_by = ? WHERE id = ?",
            (now(), access.author, node_id),
        )
        self._index(node_id)

    def restore_version(self, node_id, number, access=Access()):
        with self.write():
            node = self.get(node_id, access)
            self._may_write(access, node["parent_id"])
            old = self.current(node_id, number)
            # Przywrócenie zawsze jest osobną wersją - inaczej okno autozapisu
            # nadpisałoby właśnie to, od czego ktoś się cofa.
            stamp = now()
            self.db.execute(
                """INSERT INTO versions (node_id, number, body, sha, size, mime, author, started_at, created_at)
                   VALUES (?,?,?,?,?,?,?,?,?)""",
                (node_id, self.current(node_id)["number"] + 1, old["body"], old["sha"], old["size"], old["mime"],
                 access.author, stamp, stamp),
            )
            self._touch(node_id, access)
            return self._row(node_id)

    def update(self, node_id, access=Access(), **changes):
        """Zmiana name, parent_id, description, tags - tylko podanych."""
        with self.write():
            node = self.get(node_id, access)
            self._may_write(access, node["parent_id"])
            moving = "name" in changes or "parent_id" in changes
            if moving:
                if access.scope_id == node_id:
                    raise WikiError("Nie można przenieść folderu, który wyznacza zakres dostępu.", 403)
                name = clean_name(changes.get("name", node["name"]))
                parent_id = changes.get("parent_id", node["parent_id"])
                self._may_write(access, parent_id)
                if any(row["id"] == node_id for row in self.ancestors(parent_id)):
                    raise WikiError("Nie można przenieść folderu do niego samego.")
                taken = self.child(parent_id, name)
                if taken and taken["id"] != node_id:
                    raise WikiError(f"W tym folderze jest już „{name}”.", 409)
                self.db.execute("UPDATE nodes SET name = ?, parent_id = ? WHERE id = ?", (name, parent_id, node_id))
            if "description" in changes:
                self.db.execute(
                    "UPDATE nodes SET description = ? WHERE id = ?",
                    (str(changes["description"] or "").strip()[:2000], node_id),
                )
            if "tags" in changes:
                self.db.execute(
                    "UPDATE nodes SET tags = ? WHERE id = ?",
                    (json.dumps(clean_tags(changes["tags"]), ensure_ascii=False), node_id),
                )
            self._touch(node_id, access)
            return self._row(node_id)

    # ---------- kosz ----------

    def _subtree(self, node_id):
        return [r[0] for r in self.db.execute(
            """WITH RECURSIVE sub(id) AS (SELECT ? UNION ALL SELECT n.id FROM nodes n JOIN sub ON n.parent_id = sub.id)
               SELECT id FROM sub""", (node_id,))]

    def trash(self, node_id, access=Access()):
        with self.write():
            node = self.get(node_id, access)
            self._may_write(access, node["parent_id"])
            if access.scope_id == node_id:
                raise WikiError("Nie można usunąć folderu, który wyznacza zakres dostępu.", 403)
            for item in self._subtree(node_id):
                self.db.execute(
                    "UPDATE nodes SET trashed_at = ?, trash_root = ? WHERE id = ? AND trashed_at IS NULL",
                    (now(), node_id, item),
                )

    def trashed(self):
        rows = self.db.execute("SELECT * FROM nodes WHERE trash_root = id ORDER BY trashed_at DESC").fetchall()
        return [{**self.brief(r), "trashed_at": r["trashed_at"], "path": self.path(r["id"])} for r in rows]

    def untrash(self, node_id):
        with self.write():
            node = self.get(node_id, trashed=True)
            if node["trash_root"] != node_id:
                raise WikiError("Przywróć cały usunięty folder.")
            parent = self._row(node["parent_id"]) if node["parent_id"] else None
            parent_id = parent["id"] if parent and not parent["trashed_at"] else None
            name, number = node["name"], 2
            while self.child(parent_id, name):
                name, number = f"{node['name']} ({number})", number + 1
            self.db.execute("UPDATE nodes SET name = ?, parent_id = ? WHERE id = ?", (name, parent_id, node_id))
            self.db.execute("UPDATE nodes SET trashed_at = NULL, trash_root = NULL WHERE trash_root = ?", (node_id,))
            self._index(node_id)
            return self._row(node_id)

    def purge(self, node_id):
        """Trwałe usunięcie z kosza - jedyna operacja, której nie da się cofnąć."""
        with self.write():
            self.get(node_id, trashed=True)
            ids = self._subtree(node_id)
            marks = ",".join("?" * len(ids))
            shas = [r[0] for r in self.db.execute(
                f"SELECT DISTINCT sha FROM versions WHERE sha IS NOT NULL AND node_id IN ({marks})", ids)]
            for item in reversed(ids):
                self.db.execute("DELETE FROM search WHERE rowid = ?", (item,))
                self.db.execute("DELETE FROM nodes WHERE id = ?", (item,))
            for sha in shas:
                self._drop_blob(sha)

    def _drop_blob(self, sha):
        if not self.db.execute("SELECT 1 FROM versions WHERE sha = ? LIMIT 1", (sha,)).fetchone():
            self.blob_path(sha).unlink(missing_ok=True)

    # ---------- wyszukiwanie ----------

    def pdf_pages(self, version):
        """Tekst PDF-a strona po stronie; None, gdy to nie PDF albo nie da się go otworzyć."""
        if version is None or version["mime"] != "application/pdf":
            return None
        from . import render

        try:
            return render.page_texts(self.blob_path(version["sha"]), self.dir / "cache")
        except WikiError:
            return None

    def long_pdf_pages(self, version):
        """Strony długiego PDF-a. Krótkie Claude wczytuje w całości, więc ich treści nie szukamy."""
        pages = self.pdf_pages(version)
        return pages if pages and len(pages) > long_pdf() else None

    def _index(self, node_id):
        node = self._row(node_id)
        version = self.current(node_id)
        text = self.text_of(version) or "\n".join(self.long_pdf_pages(version) or [])
        # "AlgebraW05.pdf" ma się znaleźć także pod "algebra w05".
        spaced = re.sub(r"(?<=[a-ząćęłńóśźż])(?=[A-ZĄĆĘŁŃÓŚŹŻ])", " ", node["name"])
        self.db.execute("DELETE FROM search WHERE rowid = ?", (node_id,))
        self.db.execute(
            "INSERT INTO search (rowid, name, tags, description, body) VALUES (?,?,?,?,?)",
            (node_id, fold(f"{node['name']} {spaced}"), fold(" ".join(json.loads(node["tags"]))),
             fold(node["description"]), fold(text)),
        )
        self.db.execute("DELETE FROM links WHERE node_id = ?", (node_id,))
        if node["kind"] == "page":
            for target in {fold(m.strip().strip("/")) for m in LINK.findall(text)}:
                self.db.execute("INSERT INTO links VALUES (?, ?)", (node_id, target))

    def search(self, query, access=Access(), folder_id=None, limit=20):
        words = re.findall(r"[^\W_]+", fold(query))[:12]
        if not words:
            return []
        terms = [f'("{w}" OR "{stem(w)}"*)' for w in words]
        for joiner in (" AND ", " OR "):
            rows = self.db.execute(
                """SELECT n.*, bm25(search, 10, 6, 4, 1) AS score FROM search
                   JOIN nodes n ON n.id = search.rowid
                   WHERE search MATCH ? AND n.trashed_at IS NULL ORDER BY score""",
                (joiner.join(terms),),
            )
            found = []
            for row in rows:
                chain = [a["id"] for a in self.ancestors(row["id"])]
                if access.scope_id is not None and access.scope_id not in chain:
                    continue
                if folder_id is not None and folder_id not in chain:
                    continue
                found.append({**self.brief(row), "path": self.path(row["id"]), **self._excerpt(row["id"], words)})
                if len(found) == limit:
                    break
            if found or len(words) == 1:
                return found
        return found

    def _excerpt(self, node_id, words):
        """Fragment z trafieniem, a dla długiego PDF-a także numery najlepszych stron."""
        version = self.current(node_id)
        pages = self.long_pdf_pages(version)
        if not pages:
            return {"snippet": self._snippet(self.text_of(version) or "", words)}
        starts = [re.compile(r"(?<![^\W_])" + re.escape(stem(w))) for w in words]
        scores = []
        for number, page in enumerate(pages, 1):
            counts = [len(s.findall(fold(page))) for s in starts]
            scores.append((sum(map(bool, counts)), sum(counts), number))
        top = max(s[0] for s in scores)
        if not top:
            return {"snippet": ""}
        # Tylko strony z największą liczbą różnych szukanych słów.
        hits = sorted((s for s in scores if s[0] == top), key=lambda s: (-s[1], s[2]))
        return {
            "snippet": self._snippet(pages[hits[0][2] - 1], words),
            "pages": sorted(s[2] for s in hits[:12]),
            "pages_total": len(hits),
        }

    def _snippet(self, text, words, width=220):
        folded = fold(text)
        pattern = re.compile(r"(?<![^\W_])(?:" + "|".join(re.escape(stem(w)) for w in words) + ")")
        hits = [m.start() for m in pattern.finditer(folded)][:400]
        if not hits:
            return ""
        # Okno, w którym mieści się najwięcej różnych szukanych słów.
        def variety(start):
            window = folded[start: start + width]
            return sum(stem(w) in window for w in words)
        best = max(hits, key=variety)
        start, end = max(0, best - 50), min(len(text), best + width)
        if start:
            space = text.find(" ", start, best)
            start = space + 1 if space != -1 else start
        return ("…" if start else "") + " ".join(text[start:end].split()) + ("…" if end < len(text) else "")

    def changes(self, access=Access(), limit=50):
        rows = self.db.execute(
            """SELECT n.*, v.number, v.author, v.created_at AS changed_at FROM versions v JOIN nodes n ON n.id = v.node_id
               WHERE n.trashed_at IS NULL ORDER BY v.created_at DESC, v.id DESC"""
        )
        found = []
        for row in rows:
            if not self.in_scope(row["id"], access):
                continue
            found.append({
                "id": row["id"], "name": row["name"], "kind": row["kind"], "path": self.path(row["id"]),
                "number": row["number"], "author": row["author"], "at": row["changed_at"],
            })
            if len(found) == limit:
                break
        return found

    # ---------- ustawienia ----------

    def setting(self, key, value=None):
        if value is not None:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, value))
            return value
        row = self.db.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row[0] if row else None


def natural(name):
    """"Wykład 10" po "Wykład 9"."""
    return [(0, int(p), "") if p.isdigit() else (1, 0, p) for p in re.split(r"(\d+)", fold(name)) if p]


def guess_mime(name):
    return mimetypes.guess_type(name)[0] or "application/octet-stream"

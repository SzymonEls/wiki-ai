import base64
import re

from test_api import pdf
from wiki.store import Access


def body(result):
    failed, content = result
    assert not failed, content
    return content[0]["text"]


def test_handshake_and_auth(app, claude):
    call = claude()
    hello = call.rpc("initialize", protocolVersion="2025-06-18")["result"]
    assert hello["protocolVersion"] == "2025-06-18" and "README" in hello["instructions"]
    client = app.test_client()
    ping = {"jsonrpc": "2.0", "id": 1, "method": "ping"}
    assert client.post("/mcp", json=ping, headers={"Authorization": "Bearer " + call.secret}).status_code == 200
    assert client.post("/mcp", json=ping).status_code == 401
    assert client.post("/mcp/zly", json=ping).status_code == 401
    assert client.post(f"/mcp/{call.secret}", json=ping, headers={"Origin": "https://obca.pl"}).status_code == 403
    assert client.post(f"/mcp/{call.secret}", json={"jsonrpc": "2.0", "method": "notifications/initialized"}).status_code == 202


def test_write_edit_read(claude, store):
    call = claude()
    body(call("write_page", path="Mac/Skrypty/backup", text="Kopia o 3:00.", description="Nocna kopia", tags=["mac"]))
    assert call("write_page", path="Mac/Skrypty/backup", text="nowe")[0]
    body(call("edit_page", path="Mac/Skrypty/backup", old_text="3:00", new_text="4:00"))
    assert call("edit_page", path="Mac/Skrypty/backup", old_text="brak", new_text="x")[0]
    body(call("edit_page", path="Mac/Skrypty/backup", old_text="", new_text="Koniec."))
    page = body(call("read", path="Mac/Skrypty/backup"))
    assert "Kopia o 4:00.\n\nKoniec." in page and "Nocna kopia" in page
    rev = int(re.search(r"rev (\d+)", page)[1])
    body(call("write_page", path="Mac/Skrypty/backup", text="całość", rev=rev))
    assert "Mac/Skrypty/backup" in body(call("search", query="nocna"))
    body(call("move", path="Mac/Skrypty/backup", new_path="Mac/Kopie/nocna"))
    body(call("trash", path="Mac/Kopie/nocna"))
    assert call("read", path="Mac/Kopie/nocna")[0]
    assert len(store.trashed()) == 1


def test_readme_comes_with_the_folder(claude):
    call = claude()
    call("write_page", path="Studia/README", text="Zasady folderu")
    assert "Zasady folderu" in body(call("list_folder", path="Studia"))


def test_pdf_comes_as_pages(app, claude, store):
    store.save_file(None, "w.pdf", pdf(7))
    call = claude()
    _, content = call("read", path="w.pdf", pages="2-7")
    images = [c for c in content if c["type"] == "image"]
    assert len(images) == 5 and "Strony 2-6 z 7" in content[0]["text"]
    assert base64.b64decode(images[0]["data"])
    link = re.search(r"http\S+/dl/\S+", content[0]["text"])[0]
    assert app.test_client().get(link).data[:4] == b"%PDF"
    assert app.test_client().get(link + "x").status_code == 403
    assert call("read", path="w.pdf", pages="9")[0]


def test_scope_is_a_wall(claude, store):
    store.create_page(None, "tajne", "sekretna treść [[W01]]")
    scope = store.ensure_folder("Studia/Algebra")
    store.create_page(scope, "W01", "grupa")
    call = claude("Algebra", scope)
    assert "W01" in body(call("list_folder"))
    assert "Nic nie" in body(call("search", query="sekretna"))
    assert "tajne" not in body(call("read", path="Studia/Algebra/W01"))
    assert "tajne" not in body(call("recent_changes"))
    for tool, arguments in [
        ("read", {"path": "tajne"}),
        ("list_folder", {"path": "Studia"}),
        ("write_page", {"path": "tajne", "text": "x"}),
        ("write_page", {"path": "nowa", "text": "x"}),
        ("save_file", {"path": "Studia/x.txt", "content": "x"}),
        ("move", {"path": "Studia/Algebra/W01", "new_path": "W01"}),
        ("move", {"path": "Studia/Algebra", "new_path": "Studia/Inne"}),
        ("trash", {"path": "Studia/Algebra"}),
        ("edit_page", {"path": "tajne", "old_text": "", "new_text": "x"}),
    ]:
        failed, content = call(tool, **arguments)
        assert failed and "istnieje" not in content[0]["text"], tool
    assert not call("write_page", path="Studia/Algebra/Nowe/W02", text="x")[0]


def test_read_only(claude, store):
    store.create_page(None, "A", "x")
    call = claude("Czytelnik", None, False)
    names = {t["name"] for t in call.rpc("tools/list")["result"]["tools"]}
    assert names == {"list_folder", "search", "recent_changes", "read", "read_folder"}
    assert call("trash", path="A")[0]
    assert call("write_page", path="B", text="x")[0]


def test_bad_arguments_are_explained(claude):
    call = claude()
    assert call("read")[0] and call("read", path=5)[0] and call("read", path="A", x=1)[0]


def text_pdf(*lines):
    """Najprostszy PDF z tekstem: jedna strona na wiersz."""
    objects = ["<< /Type /Catalog /Pages 2 0 R >>",
               f"<< /Type /Pages /Count {len(lines)} /Kids [{' '.join(f'{4 + 2 * i} 0 R' for i in range(len(lines)))}] >>",
               "<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    for i, line in enumerate(lines):
        stream = f"BT /F1 12 Tf 20 100 Td ({line}) Tj ET"
        objects.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] /Contents {5 + 2 * i} 0 R "
                       "/Resources << /Font << /F1 3 0 R >> >> >>")
        objects.append(f"<< /Length {len(stream)} >>\nstream\n{stream}\nendstream")
    out, offsets = "%PDF-1.4\n", []
    for number, body in enumerate(objects, 1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n{body}\nendobj\n"
    table = "".join(f"{o:010} 00000 n \n" for o in offsets)
    return (out + f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n{table}trailer << /Size {len(objects) + 1} "
            f"/Root 1 0 R >>\nstartxref\n{len(out)}\n%%EOF").encode()


def test_read_folder_gives_everything(store, claude):
    folder = store.ensure_folder("Algebra", Access())
    store.save_file(folder, "W10.pdf", text_pdf("dziesiaty"), Access())
    store.save_file(folder, "W09.pdf", text_pdf("pierwsza", "druga"), Access())
    store.save_file(folder, "foto.bin", b"\x00\xff\xfe\x00", Access())
    store.create_page(folder, "README", "zasady", Access())
    store.save_file(store.ensure_folder("Inne", Access()), "W01.pdf", text_pdf("obcy"), Access())
    _, content = claude()("read_folder", path="Algebra")
    body = content[0]["text"]
    order = [body.index(s) for s in ("zasady", "W09.pdf, strona 1 z 2\npierwsza", "strona 2 z 2\ndruga", "dziesiaty")]
    assert order == sorted(order) and "część 1 z 1" in body and "obcy" not in body and "foto.bin" in body


def test_read_folder_parts_and_scope(store, claude, monkeypatch):
    monkeypatch.setattr("wiki.mcp.FOLDER_LIMIT", 60)
    folder = store.ensure_folder("Algebra", Access())
    for i in range(4):
        store.create_page(folder, f"s{i}", f"tekst{i} " * 5, Access())
    call = claude(scope_id=folder)
    first = call("read_folder", path="Algebra")[1][0]["text"]
    total = int(first.split(" z ")[1].split(".")[0])
    assert total > 1 and "part=2" in first
    whole = "".join(call("read_folder", path="Algebra", part=n)[1][0]["text"] for n in range(1, total + 1))
    assert all(whole.count(f"tekst{i}") == 5 for i in range(4))
    assert call("read_folder", path="Algebra", part=total + 1)[0]
    store.ensure_folder("Tajne", Access())
    assert call("read_folder", path="Tajne")[0]


def test_pdf_text_restores_tex_letters():
    from wiki.render import _tidy
    assert _tidy("1 ≤ \uebe9 ≤ m\r\n⎡\r\n⎢\r\n⎣\r\n\uebe111\r\n⎤\r\n⎥\r\n⎦\r\n\x02\uebf8\x03") == "1 ≤ i ≤ m\n[\na11\n]\n[x]"


def test_long_pdf_is_searched_not_loaded(store, claude):
    folder = store.ensure_folder("Analiza", Access())
    lines = ["spis tresci"] + ["zwykly tekst"] * 60
    lines[46] = "calkowanie przez podstawienie"
    lines[52] = "calkowania przez podstawienie i calkowanie"
    lines[55] = "tylko calkowanie"
    lines[59] = "koniec skryptu"
    store.save_file(folder, "Skrypt.pdf", text_pdf(*lines), Access())
    store.save_file(folder, "W01.pdf", text_pdf("krotki podstawienie wyklad"), Access())
    call = claude()

    whole = call("read_folder", path="Analiza")[1][0]["text"]
    assert "krotki podstawienie wyklad" in whole and "spis tresci" in whole
    assert "61 stron, NIE wczytano" in whole and "koniec skryptu" not in whole

    found = call("search", query="całkowanie podstawienie")[1][0]["text"]
    assert "strony: 47, 53\n" in found and "W01" not in found
    assert "koniec skryptu" in call("read_folder", path="Analiza/Skrypt.pdf")[1][0]["text"]


def test_existing_pdfs_are_indexed_after_limit_change(store, monkeypatch):
    folder = store.ensure_folder("A", Access())
    store.save_file(folder, "W.pdf", text_pdf("jeden", "wyznacznik"), Access())
    assert store.search("wyznacznik") == []
    monkeypatch.setenv("WIKI_LONG_PDF", "1")
    store.init()
    assert store.search("wyznacznik")[0]["pages"] == [2]
    monkeypatch.delenv("WIKI_LONG_PDF")
    store.init()
    assert store.search("wyznacznik") == []


def test_broken_pdf_can_be_saved(store, claude):
    store.save_file(store.ensure_folder("A", Access()), "zly.pdf", b"%PDF-1.4 smieci", Access())
    assert "zly.pdf" in claude()("read_folder", path="A")[1][0]["text"]

"""Strona (jeden widok, resztę robi JS), jej API oraz /api/files dla skryptów."""

from flask import Blueprint, current_app, g, jsonify, redirect, render_template, request, send_file
from itsdangerous import BadSignature, URLSafeTimedSerializer

from . import auth, get_store, render
from .store import Access, WikiError, split_path

bp = Blueprint("api", __name__)

# Tylko te typy przeglądarka może otworzyć na miejscu. SVG i HTML mogłyby
# uruchomić skrypt w domenie wiki, więc zawsze są pobierane.
INLINE = {"application/pdf", "image/png", "image/jpeg", "image/gif", "image/webp"}


@bp.get("/")
@bp.get("/w/<path:_path>")
@bp.get("/widok/<_path>")
def index(_path=""):
    return render_template("app.html") if auth.logged_in() else redirect("/login")


def send_version(store, node, version, private=True):
    if version["body"] is not None:
        import io

        name = node["name"] if node["name"].endswith(".md") else node["name"] + ".md"
        return send_file(io.BytesIO(version["body"].encode()), "text/markdown; charset=utf-8", True, name)
    return send_file(
        store.blob_path(version["sha"]).resolve(), version["mime"],
        as_attachment=version["mime"] not in INLINE or "download" in request.args,
        download_name=node["name"], etag=version["sha"], conditional=True,
    )


def details(store, node):
    data = {**store.brief(node), "path": store.path(node["id"])}
    version = store.current(node["id"])
    data["backlinks"] = store.backlinks(node["id"])
    if version is not None:
        data.update(number=version["number"], size=version["size"], mime=version["mime"], text=store.text_of(version))
        if version["mime"] == "application/pdf":
            try:
                data["pages"] = render.page_count(store.blob_path(version["sha"]))
            except WikiError:
                data["pages"] = 0
    return data


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        raise WikiError("Oczekiwano JSON-a.")
    return data


def opt_id(value):
    if value is None or (isinstance(value, int) and not isinstance(value, bool)):
        return value
    raise WikiError("Nieprawidłowy identyfikator.")


@bp.before_request
def guard():
    # /api/files ma własne sprawdzanie (token), a strona i /dl nie są tu API.
    if request.path.startswith("/api/") and request.endpoint != "api.files":
        auth.owner_only()


@bp.get("/api/tree")
def tree():
    return jsonify(get_store().tree())


@bp.post("/api/nodes")
def create():
    store, data = get_store(), body()
    parent_id = opt_id(data.get("parent_id"))
    if data.get("kind") == "folder":
        node = store.create_folder(parent_id, data.get("name"))
    else:
        node = store.create_page(parent_id, data.get("name"), str(data.get("text") or ""))
    return jsonify(details(store, node)), 201


@bp.get("/api/node/<int:node_id>")
def read(node_id):
    store = get_store()
    return jsonify(details(store, store.get(node_id)))


@bp.patch("/api/node/<int:node_id>")
def update(node_id):
    store, data = get_store(), body()
    changes = {k: data[k] for k in ("name", "parent_id", "description", "tags") if k in data}
    if "parent_id" in changes:
        opt_id(changes["parent_id"])
    return jsonify(details(store, store.update(node_id, **changes)))


@bp.put("/api/node/<int:node_id>/text")
def write(node_id):
    store, data = get_store(), body()
    if not isinstance(data.get("text"), str):
        raise WikiError("Brak treści.")
    return jsonify(store.brief(store.write_page(node_id, data["text"], data.get("rev"))))


@bp.delete("/api/node/<int:node_id>")
def trash(node_id):
    get_store().trash(node_id)
    return "", 204


@bp.get("/api/node/<int:node_id>/versions")
def versions(node_id):
    store = get_store()
    store.get(node_id)
    return jsonify(store.versions(node_id))


@bp.get("/api/node/<int:node_id>/versions/<int:number>")
def version(node_id, number):
    store = get_store()
    store.get(node_id)
    found = store.current(node_id, number)
    return jsonify(number=number, author=found["author"], created_at=found["created_at"], text=store.text_of(found))


@bp.post("/api/node/<int:node_id>/versions/<int:number>/restore")
def restore(node_id, number):
    store = get_store()
    return jsonify(details(store, store.restore_version(node_id, number)))


@bp.get("/api/node/<int:node_id>/raw")
def raw(node_id):
    store = get_store()
    node = store.get(node_id)
    found = store.current(node_id, request.args.get("v", type=int))
    if found is None:
        raise WikiError("Folder nie ma treści.")
    return send_version(store, node, found)


@bp.get("/api/node/<int:node_id>/page/<int:number>.png")
def pdf_page(node_id, number):
    store = get_store()
    store.get(node_id)
    found = store.current(node_id, request.args.get("v", type=int))
    if found is None or found["mime"] != "application/pdf":
        raise WikiError("To nie jest PDF.")
    data = render.page_image(store.blob_path(found["sha"]), number, 1600, store.dir / "cache")
    response = current_app.response_class(data, mimetype="image/png")
    response.headers["Cache-Control"] = "private, max-age=86400"
    return response


@bp.post("/api/upload")
def upload():
    store, file = get_store(), request.files.get("file")
    if file is None:
        raise WikiError("Brak pliku.")
    parent_id = request.form.get("parent_id", type=int)
    node, outcome = store.save_file(parent_id, request.form.get("name") or file.filename, file.read())
    return jsonify(**details(store, node), outcome=outcome)


@bp.get("/api/search")
def search():
    return jsonify(get_store().search(request.args.get("q", ""), limit=30))


@bp.get("/api/changes")
def changes():
    return jsonify(get_store().changes(limit=min(request.args.get("limit", 60, int), 200)))


@bp.get("/api/trash")
def trashed():
    return jsonify(get_store().trashed())


@bp.post("/api/trash/<int:node_id>/restore")
def untrash(node_id):
    store = get_store()
    return jsonify(details(store, store.untrash(node_id)))


@bp.delete("/api/trash/<int:node_id>")
def purge(node_id):
    get_store().purge(node_id)
    return "", 204


@bp.get("/api/tokens")
def tokens():
    store = get_store()
    return jsonify([
        {
            "id": r["id"], "name": r["name"], "can_write": bool(r["can_write"]), "last_used_at": r["last_used_at"],
            "scope": store.path(r["scope_id"]) if r["scope_id"] else None,
        }
        for r in store.db.execute("SELECT * FROM tokens ORDER BY name")
    ])


@bp.post("/api/tokens")
def new_token():
    data = body()
    secret = auth.create_token(get_store(), data.get("name"), opt_id(data.get("scope_id")), data.get("can_write"))
    return jsonify(secret=secret, base=request.host_url.rstrip("/")), 201


@bp.delete("/api/tokens/<int:token_id>")
def revoke(token_id):
    get_store().db.execute("DELETE FROM tokens WHERE id = ?", (token_id,))
    return "", 204


# ---------- dla skryptów i Claude Code ----------


@bp.route("/api/files/<path:path>", methods=["GET", "PUT"])
def files(path):
    """Plik pod ścieżką. PUT tworzy brakujące foldery, a identyczną zawartość pomija."""
    access = auth.token_access(auth.bearer())
    if access is None:
        if request.headers.get("Authorization") or request.method != "GET" or not auth.logged_in():
            raise WikiError("Nieprawidłowy albo brakujący token.", 401)
        access = Access()
    store = get_store()
    if request.method == "GET":
        node = store.find(path, access)
        if node is None or node["kind"] == "folder":
            raise WikiError("To folder, nie plik.")
        return send_version(store, node, store.current(node["id"]))
    parts = split_path(path)
    if not parts:
        raise WikiError("Brak nazwy pliku.")
    data = request.get_data()
    with store.write():
        parent_id = store.ensure_folder("/".join(parts[:-1]), access)
        node, outcome = store.save_file(parent_id, parts[-1], data, access)
    status = 201 if outcome == "created" else 200
    return jsonify(path=store.path(node["id"]), outcome=outcome, number=store.current(node["id"])["number"]), status


def signer():
    return URLSafeTimedSerializer(current_app.config["SECRET_KEY"], salt="download")


def download_link(node_id, number):
    return f"{request.host_url}dl/{signer().dumps([node_id, number])}"


@bp.get("/dl/<ticket>")
def download(ticket):
    """Link z MCP: jeden plik, jedna wersja, ważny kwadrans, bez logowania."""
    try:
        node_id, number = signer().loads(ticket, max_age=900)
    except BadSignature:
        raise WikiError("Link wygasł. Odczytaj plik jeszcze raz, żeby dostać nowy.", 403) from None
    store = get_store()
    return send_version(store, store.get(node_id), store.current(node_id, number))

import base64
import re

from test_api import pdf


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
    assert names == {"list_folder", "search", "recent_changes", "read"}
    assert call("trash", path="A")[0]
    assert call("write_page", path="B", text="x")[0]


def test_bad_arguments_are_explained(claude):
    call = claude()
    assert call("read")[0] and call("read", path=5)[0] and call("read", path="A", x=1)[0]

import io

import pytest
from PIL import Image

from wiki import create_app
from wiki.auth import create_token


def pdf(pages=2):
    out = io.BytesIO()
    sheets = [Image.new("RGB", (300, 400), (250, 250 - 20 * i, 250)) for i in range(pages)]
    sheets[0].save(out, "PDF", save_all=True, append_images=sheets[1:])
    return out.getvalue()


def test_everything_needs_login(app, store):
    client = app.test_client()
    assert client.get("/").status_code == 302
    for rule in app.url_map.iter_rules():
        if rule.rule.startswith("/api/"):
            url = rule.rule.replace("<int:node_id>", "1").replace("<int:number>", "1").replace("<int:token_id>", "1").replace("<path:path>", "x")
            for method in rule.methods - {"HEAD", "OPTIONS"}:
                assert client.open(url, method=method, headers={"X-Wiki": "1"}).status_code == 401, (method, url)


def test_foreign_form_is_refused(web):
    assert web.post("/api/nodes", json={"name": "A"}, headers={"X-Wiki": ""}).status_code == 403


def test_password_change_and_lockout(app, store):
    client = app.test_client()
    for _ in range(10):
        assert client.post("/login", data={"password": "zle"}).status_code == 401
    assert client.post("/login", data={"password": "testowe-haslo"}).status_code == 429


def test_page_life(web):
    page = web.post("/api/nodes", json={"name": "Strona", "text": "raz"}).json
    url = f"/api/node/{page['id']}"
    assert web.put(url + "/text", json={"text": "dwa", "rev": page["rev"]}).status_code == 200
    stale = web.put(url + "/text", json={"text": "trzy", "rev": page["rev"]})
    assert stale.status_code == 409 and stale.json["rev"]
    assert web.patch(url, json={"description": "opis", "tags": ["#a", "a", "b"]}).json["tags"] == ["a", "b"]
    assert web.get(url).json["text"] == "dwa"


def test_push_with_token(app, store, web):
    headers = {"Authorization": "Bearer " + create_token(store, "Skrypt", None, True)}
    client = app.test_client()
    url = "/api/files/Studia/Algebra/W05.pdf"
    data = pdf()
    first = client.put(url, data=data, headers=headers)
    assert first.status_code == 201 and first.json["path"] == "Studia/Algebra/W05.pdf"
    assert client.put(url, data=data, headers=headers).json["outcome"] == "unchanged"
    assert client.get(url, headers=headers).data == data
    assert client.put(url, data=data).status_code == 401
    # Sesja przeglądarki nie wystarcza do PUT - to droga dla skryptów.
    assert web.put(url, data=data).status_code == 401
    node = store.find("Studia/Algebra/W05.pdf")
    assert web.get(f"/api/node/{node['id']}").json["pages"] == 2
    assert web.get(f"/api/node/{node['id']}/page/2.png").data[:4] == b"\x89PNG"
    assert web.get(f"/api/node/{node['id']}/page/3.png").status_code == 404


@pytest.mark.parametrize("name", ["x.html", "x.svg"])
def test_active_content_is_never_inline(web, name):
    node = web.post("/api/upload", data={"file": (io.BytesIO(b"<script>1</script>"), name)}).json
    assert web.get(f"/api/node/{node['id']}/raw").headers["Content-Disposition"].startswith("attachment")


def test_settings_from_env_file(tmp_path, monkeypatch):
    monkeypatch.setenv("WIKI_MAX_MB", "7")  # zmienna środowiska wygrywa z plikiem
    monkeypatch.setenv("WIKI_TZ", "")
    monkeypatch.delenv("WIKI_TZ")
    (tmp_path / ".env").write_text("WIKI_MAX_MB=5\nWIKI_TZ=UTC\n")
    config = create_app(tmp_path).config
    assert config["MAX_CONTENT_LENGTH"] == 7 * 1024 * 1024
    assert config["TIMEZONE"] == "UTC"

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))

from wiki import create_app
from wiki.auth import create_token, set_password
from wiki.store import Store

PASSWORD = "testowe-haslo"


@pytest.fixture
def app(tmp_path):
    return create_app(tmp_path, TESTING=True)


@pytest.fixture
def store(app, tmp_path):
    opened = Store(tmp_path)
    set_password(opened, PASSWORD)
    yield opened
    opened.close()


@pytest.fixture
def web(app, store):
    client = app.test_client()
    client.environ_base["HTTP_X_WIKI"] = "1"
    assert client.post("/login", data={"password": PASSWORD}).status_code == 302
    return client


@pytest.fixture
def claude(app, store):
    """claude(nazwa, scope_id, can_write) → funkcja wołająca narzędzia MCP."""

    def connect(name="Claude", scope_id=None, can_write=True):
        secret = create_token(store, name, scope_id, can_write)
        client = app.test_client()

        def rpc(method, **params):
            return client.post(f"/mcp/{secret}", json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params}).json

        def call(tool, **arguments):
            result = rpc("tools/call", name=tool, arguments=arguments)["result"]
            return result["isError"], result["content"]

        call.rpc, call.secret = rpc, secret
        return call

    return connect

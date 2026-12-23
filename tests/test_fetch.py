import io
import urllib.request
from email.message import Message

import pytest

from wiki import fetch
from wiki.store import Access, WikiError

URL = "https://apps.usos.pwr.edu.pl/apps/f/abc/ANALIZA%203-A.pdf"


@pytest.fixture
def remote(monkeypatch):
    """remote(treść, nagłówki) ustawia, co odda serwer; pamięta, o co go pytano."""
    asked = []

    def answer(body, **headers):
        class Opener:
            def open(self, request, timeout):
                asked.append(request.full_url)
                response = io.BytesIO(body)
                response.headers = headers
                return response
        monkeypatch.setattr(urllib.request, "build_opener", lambda *_: Opener())
        return asked

    return answer


@pytest.mark.parametrize("url", [
    "http://apps.usos.pwr.edu.pl/a.pdf", "https://example.com/a.pdf", "https://127.0.0.1/a.pdf",
    "https://apps.usos.pwr.edu.pl.example.com/a.pdf", "https://apps.usos.pwr.edu.pl@example.com/a.pdf",
    "https://apps.usos.pwr.edu.pl:8000/a.pdf", "file:///etc/passwd", "https://x:y@apps.usos.pwr.edu.pl/a.pdf", "https://[", "",
])
def test_only_allowed_addresses(url, remote):
    asked = remote(b"%PDF-1.5")
    with pytest.raises(WikiError):
        fetch.pdf_from(url, 1000)
    assert asked == []


def test_redirect_cannot_leave_allowed_hosts():
    request = urllib.request.Request(URL)
    with pytest.raises(WikiError):
        fetch.CheckedRedirects().redirect_request(request, None, 302, "", Message(), "https://example.com/x.pdf")
    assert fetch.CheckedRedirects().redirect_request(request, None, 302, "", Message(), URL)


def test_rejects_wrong_content(remote):
    for body, headers, limit in ((b"<html>zaloguj", {}, 1000), (b"%PDF-" + b"x" * 50, {}, 20), (b"%PDF-1", {"Content-Length": "99"}, 1000)):
        remote(body, **headers)
        with pytest.raises(WikiError):
            fetch.pdf_from(URL, limit)


def test_save_from_url(store, claude, remote):
    remote(b"%PDF-1.5 a")
    call = claude()
    assert "Utworzono: Test/ANALIZA 3-A.pdf" in call("save_from_url", url=URL, folder="Test")[1][0]["text"]
    assert "Bez zmian" in call("save_from_url", url=URL, folder="Test")[1][0]["text"]
    remote(b"%PDF-1.5 b")
    assert "Nowa wersja" in call("save_from_url", url=URL, folder="Test")[1][0]["text"]
    assert "Test/W3.pdf" in call("save_from_url", url=URL, folder="Test", name="W3")[1][0]["text"]


def test_save_from_url_respects_access(store, claude, remote):
    scope = store.ensure_folder("Moje", Access())
    remote(b"%PDF-1.5")
    assert claude("a", scope_id=scope)("save_from_url", url=URL, folder="Inne")[0]
    assert claude("b", can_write=False)("save_from_url", url=URL, folder="Moje")[0]
    assert [n["name"] for n in store.tree()] == ["Moje"]

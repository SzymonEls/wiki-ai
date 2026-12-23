"""Pobiera PDF z linku - tylko z dopuszczonych adresów, żeby serwer nie sięgał, gdzie popadnie."""

import os
import time
import urllib.error
import urllib.parse
import urllib.request
from http.client import HTTPException

from .store import WikiError

SOCKET_TIMEOUT = 20
TOTAL_TIMEOUT = 90  # poniżej limitu gunicorna (120 s)


def allowed_hosts():
    value = os.environ.get("WIKI_FETCH_HOSTS")
    value = "apps.usos.pwr.edu.pl" if value is None else value
    return [host.strip().lower() for host in value.split(",") if host.strip()]


def check_url(url):
    try:
        parts = urllib.parse.urlsplit(url.strip())
        port = parts.port
    except ValueError:
        raise WikiError("To nie jest poprawny link.") from None
    if parts.scheme != "https" or port not in (None, 443) or parts.username is not None or not parts.hostname:
        raise WikiError("Link musi zaczynać się od https:// i nie może zawierać portu ani loginu.")
    if parts.hostname.lower() not in allowed_hosts():
        raise WikiError(
            f"Wiki nie pobiera plików z {parts.hostname}. Dozwolone: {', '.join(allowed_hosts()) or 'żadne adresy'} "
            "(ustawienie WIKI_FETCH_HOSTS)."
        )
    # Link wklejony z wiadomości bywa z odstępami i polskimi znakami.
    path = urllib.parse.quote(parts.path, safe="/%:@!$&'()*+,;=~-._")
    query = urllib.parse.quote(parts.query, safe="/%:@!$&'()*+,;=~-._?")
    return urllib.parse.urlunsplit(("https", parts.hostname, path, query, ""))


class CheckedRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def pdf_from(url, limit):
    """(nazwa z linku, bajty)."""
    url = check_url(url)
    deadline = time.monotonic() + TOTAL_TIMEOUT
    request = urllib.request.Request(url, headers={"User-Agent": "wiki"})
    data = bytearray()
    try:
        with urllib.request.build_opener(CheckedRedirects).open(request, timeout=SOCKET_TIMEOUT) as response:
            while chunk := response.read1(65536):
                data += chunk
                if len(data) > limit:
                    raise WikiError(f"Plik jest większy niż {limit // 1024 // 1024} MB.", 413)
                if time.monotonic() > deadline:
                    raise WikiError("Pobieranie trwa za długo.", 504)
            expected = response.headers.get("Content-Length")
    except urllib.error.HTTPError as error:
        raise WikiError(f"Pod tym linkiem nie ma pliku (HTTP {error.code}). Mógł wygasnąć.", 502) from None
    except (OSError, HTTPException):
        raise WikiError("Nie udało się pobrać pliku: serwer nie odpowiada.", 502) from None
    if expected and expected.isdigit() and int(expected) != len(data):
        raise WikiError("Plik pobrał się tylko częściowo. Spróbuj ponownie.", 502)
    if not data.startswith(b"%PDF-"):
        raise WikiError("To nie jest PDF. Link mógł wygasnąć albo wymaga logowania.", 422)
    name = urllib.parse.unquote(urllib.parse.urlsplit(url).path).rstrip("/").rsplit("/", 1)[-1]
    return name, bytes(data)

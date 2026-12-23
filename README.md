# Wiki

Zewnętrzna pamięć dla Claude: foldery, a w nich strony Markdown i pliki dowolnego typu, z historią
zmian i wyszukiwarką. Ty korzystasz przez przeglądarkę, Claude przez MCP. Wiki tylko przechowuje
i podaje; treść interpretuje Claude.

## Lokalnie

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python manage.py password
.venv/bin/python manage.py run        # http://127.0.0.1:5055
.venv/bin/pytest
```

## Na serwerze (Docker)

Tak samo jak Productivity App i stacja diagnostyczna: jeden kontener (gunicorn na porcie 8000) za
nginx, dane w katalogu montowanym jako wolumen. Obraz buduje się prosto z GitHuba, więc na serwerze
nie ma klonu repozytorium. Katalog instancji zawiera tylko `docker-compose.yml`, `update.sh`
i `instance/`, które powstaje samo.

```bash
docker network create reverse_proxy          # raz na serwer, jeśli jeszcze nie istnieje
mkdir -p /srv/projects/wiki-ai && cd /srv/projects/wiki-ai
curl -fsSLO https://raw.githubusercontent.com/SzymonEls/wiki-ai/main/docker-compose.yml
curl -fsSLO https://raw.githubusercontent.com/SzymonEls/wiki-ai/main/update.sh
chmod +x update.sh
./update.sh
docker logs wiki-ai                           # przy pierwszym starcie: wylosowane hasło
docker exec -it wiki-ai python manage.py password   # własne hasło
```

Kontener nie wystawia portu. Nginx w sieci `reverse_proxy` łączy się z nim po nazwie:

```nginx
server {
    server_name wiki.example.com;
    client_max_body_size 100m;               # największy plik, jak WIKI_MAX_MB
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location / {
        proxy_pass http://wiki-ai:8000;
    }
    # Adres konektora claude.ai zawiera sekret, więc nie powinien trafiać do logów.
    location /mcp/ {
        access_log off;
        proxy_pass http://wiki-ai:8000;
    }
    # listen 443 ssl; … certyfikat (np. certbot)
}
```

Wiki wymaga HTTPS: po zwykłym http logowanie się nie uda.

### Aktualizacje (`update.sh` + container-updater)

`update.sh` buduje obraz od zera z najnowszego commita na GitHubie i dopiero potem podmienia
kontener, więc przy nieudanym budowaniu zostaje działająca stara wersja. Dane w `./instance` zostają.

Ręcznie: `./update.sh`. Automatycznie: [container-updater](https://github.com/SzymonEls/container-updater)
uruchamia go po każdym nowym commicie – wystarczy dopisać projekt do `config/updater.yaml`:

```yaml
projects:
  wiki-ai:
    repo: https://github.com/SzymonEls/wiki-ai.git#main
    path: /srv/projects/wiki-ai
```

### Kopia zapasowa

Całość danych jest w `./instance`. Spójną kopię działającej wiki robi `backup`, a `export` zapisuje
drzewo jako zwykłe foldery:

```bash
docker exec wiki-ai python manage.py backup /app/instance/backup
docker exec wiki-ai python manage.py export /app/instance/export
```

## Podłączenie Claude

W zakładce **Dostęp** utwórz osobny dostęp dla każdego klienta. Wybierasz folder, który widzi, i czy
może pisać. Po utworzeniu dostajesz adres dla claude.ai i gotowe polecenie dla Claude Code.

- **Claude Code:** wklej polecenie, a do `~/.claude/CLAUDE.md` dopisz np.:

  > Moja wiki (MCP `wiki`) opisuje mój Mac, serwer i własne skrypty. Zanim zaczniesz szukać, jak coś
  > jest skonfigurowane, sprawdź ją. Gdy dodasz lub zmienisz skrypt, usługę albo konfigurację,
  > zaktualizuj odpowiednią stronę.

- **Projekt na claude.ai:** dodaj własny konektor z tym adresem, a w instrukcji projektu napisz np.:

  > Materiały są w wiki w folderze Algebra. Na początku rozmowy wczytaj go w całości przez read_folder.

Strona `README` w folderze trafia do Claude razem z listą plików, więc tam opisuj lokalne zasady.

## Wysyłanie plików ze skryptu

```bash
WIKI_URL=https://… WIKI_TOKEN=… tools/wiki-push Studia/Algebra/Wykłady AlgebraW05.pdf
```

To samo bez narzędzia: `PUT /api/files/<ścieżka>` z nagłówkiem `Authorization: Bearer <token>`
i plikiem jako treścią żądania. Polskie znaki w ścieżce trzeba zakodować procentowo.

## Ustawienia

Zmienne środowiska albo plik `instance/.env` (wzór: `instance/.env.example`).

| Zmienna | Domyślnie | Znaczenie |
|---|---|---|
| `WIKI_DATA` | `instance/` | katalog bazy i plików |
| `WIKI_PRODUCTION` | wyłączone | `1` za reverse proxy z HTTPS (obraz Dockera włącza to sam) |
| `WIKI_TZ` | `Europe/Warsaw` | strefa czasowa dat pokazywanych Claude |
| `WIKI_MAX_MB` | `100` | największy plik |
| `WIKI_LONG_PDF` | `40` | dłuższy PDF (w stronach) nie wczytuje się z całym folderem, tylko jest przeszukiwany |
| `WIKI_FETCH_HOSTS` | `apps.usos.pwr.edu.pl` | serwery (po przecinku), z których Claude może zapisać PDF przez link |
| `PORT` | `5055` | port lokalny |

## Kod

- `wiki/store.py` – drzewo, wersje, kosz, wyszukiwanie; tylko tu jest SQL treści
- `wiki/mcp.py` – narzędzia Claude, `wiki/api.py` – API strony i skryptów, `wiki/auth.py` – hasło i tokeny
- `wiki/static/js/` – interfejs w modułach JS, bez budowania
- `frontend/` – źródło `wiki/static/vendor/`; po zmianie bibliotek: `npm install && npm run build`

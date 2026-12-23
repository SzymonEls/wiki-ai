---
name: aplikacje-webowe
description: Opisuje, jak u użytkownika powstają i są wdrażane aplikacje webowe - Flask, SQLite, wygodny interfejs w JS, Docker budowany z GitHuba, update.sh i container-updater, nginx, konektor MCP dla Claude. Użyj go zawsze, gdy użytkownik chce stworzyć nową aplikację webową, stronę z panelem, narzędzie w przeglądarce lub małe API („przygotuj tutaj jakąś apkę”, „zrób coś we Flasku”), przygotować projekt pod wdrożenie, postawić go na serwerze, dodać do niego MCP albo zrobić coś „tak jak w wiki / productivity app / stacji diagnostycznej”, nawet jeśli nie poda technologii. W istniejącym projekcie o innej technologii trzymaj się jego zasad. Nie służy do motywów i wtyczek sklepów, rozszerzeń przeglądarki ani jednorazowych skryptów.
---

# Aplikacje webowe

Aplikacje użytkownika są małe, robione dla siebie lub jednego klienta i mają działać latami bez opieki. Dlatego wszystkie mają ten sam, prosty układ: jeden kontener, jeden plik bazy, mało zależności. Trzymaj się go, chyba że użytkownik chce inaczej.

Wzorem jest repozytorium `wiki-ai` (`~/Documents/GitHub/wiki-ai` lub `https://github.com/SzymonEls/wiki-ai`). Zanim napiszesz pliki wdrożeniowe, przeczytaj je tam i dostosuj, zamiast pisać od zera. Gdy wzór i ten opis się różnią, ważniejszy jest wzór.

## Przebieg pracy

1. **Plan.** Przy nowej aplikacji najpierw przedstaw krótki plan: co robi, model danych, ekrany, technologie, czego świadomie nie robi. Pytaj tylko o decyzje, które zmieniają plan. Poczekaj na zgodę.
2. **Budowa.** Zbuduj całość działającą lokalnie, z testami.
3. **Pokaz.** Uruchom aplikację, przejdź główne ścieżki w przeglądarce i pokaż zrzuty ekranu: komputer, telefon, jasny i ciemny motyw.
4. **Wdrożenie.** Dopiero gdy użytkownik o to poprosi: pliki wdrożeniowe, repozytorium, instrukcja dla serwera.

Commituj, wypychaj i twórz repozytorium tylko na prośbę. Wypchnięcie na `main` wdraża aplikację na serwer, więc wcześniej uruchom testy. Przed upublicznieniem repozytorium sprawdź pliki i historię pod kątem sekretów i prywatnych danych.

## Zakres

- Rób to, o co prosi użytkownik, bez dokładania funkcji na zapas.
- Model danych ma być uniwersalny. Nie wpisuj na sztywno pojęć z jednego przykładu: wiki ma foldery, a nie „przedmioty”.
- Jeśli z aplikacji ma korzystać Claude, aplikacja przechowuje i podaje dane, a przetwarza je Claude. Nie dodawaj do niej własnych wywołań modeli.

## Technologie

- **Backend:** Flask i Python 3.13, blueprinty, `create_app()`. Zależności przypięte dokładnie (`==`) w `requirements.txt`; każda dodatkowa musi się opłacać.
- **Baza:** SQLite w `instance/`. Przy prostym modelu zwykłe `sqlite3` (WAL, `foreign_keys`), przy wielu powiązanych modelach i użytkownikach Flask-SQLAlchemy z migracjami. Zmiana schematu musi zadziałać na istniejącej bazie przy starcie.
- **Frontend:** czysty JS w modułach i własny CSS, bez dużego frameworka. Wygoda jest ważna: akcje bez przeładowania strony, skróty klawiszowe, przeciąganie, autozapis, czytelne błędy. Ma działać na telefonie, w jasnym i ciemnym motywie. Biblioteki serwuj z aplikacji, nie z CDN.
- **Język:** interfejs po polsku, prostym językiem. Komentarze, commity i README w języku projektu, w nowym po polsku.
- **Czas:** `Europe/Warsaw`, niezależnie od strefy serwera.
- **Testy:** `pytest`, na tymczasowej bazie, nigdy na prawdziwych danych.

## Bezpieczeństwo

- Hasła tylko jako skróty, limit prób logowania, ciasteczka `HttpOnly`, `SameSite=Lax`, a w produkcji `Secure`.
- Ochrona przed CSRF przy każdej zmianie danych, nagłówek CSP, w produkcji `ProxyFix` dla jednego proxy.
- Treść od użytkowników i z plików zawsze oczyszczona przed wyświetleniem.
- Klucz sesji losowany przy pierwszym starcie i trwały. Pierwsze hasło też losowane i pokazane raz w logach kontenera, nigdy domyślne (wyjątek: publiczne demo).
- Sekrety tylko w `instance/`, poza repozytorium i obrazem.

## MCP, gdy z aplikacji ma korzystać Claude

- Bezstanowe `POST /mcp` pisane wprost we Flasku: JSON-RPC z `initialize`, `ping`, `tools/list`, `tools/call`. Wzór: `wiki/mcp.py`.
- Dwa wejścia: `Authorization: Bearer <token>` dla Claude Code i `POST /mcp/<sekret>` dla konektora claude.ai, który dzięki temu działa bez logowania. Dostępy tworzy się i unieważnia w aplikacji.
- Adres z sekretem nie może trafiać do logów: gunicorn bez `--access-logfile`, w nginx osobny `location /mcp/` z `access_log off`.
- Narzędzi ma być niewiele, z opisami, po których wiadomo, kiedy ich użyć. Długie wyniki dziel na części, bo claude.ai przyjmuje ok. 150 tys. znaków naraz.
- Każda nowa funkcja aplikacji trafia też do MCP, razem z testem.

## Wdrożenie

Serwer nie ma sklonowanego repozytorium. W katalogu instancji leżą tylko `docker-compose.yml`, `update.sh` i dane, a obraz buduje się prosto z GitHuba. `container-updater` sprawdza `main` i po nowym commicie uruchamia `update.sh`.

Pliki w repozytorium:

| Plik | Zasady |
|---|---|
| `Dockerfile` | `python:3.13-slim`, gunicorn na `0.0.0.0:8000`, `GUNICORN_*` z wartościami domyślnymi |
| `docker-compose.yml` | jak niżej |
| `docker-entrypoint.sh` | tworzy lub migruje bazę, losuje sekrety, wczytuje `GUNICORN_*` z `instance/.env`, na końcu `exec "$@"`; bezpieczny przy każdym starcie |
| `update.sh` | wykonywalny, `set -e`, najpierw budowanie, potem podmiana |
| `instance/.env.example` | wszystkie ustawienia z opisem; aplikacja działa też bez pliku `.env` |
| `.dockerignore`, `.gitignore` | pomijają `instance/`, `.env`, `.venv/` (w Git zostaje `.env.example`) |
| `README.md` | uruchomienie lokalne, pierwsze wdrożenie, ustawienia, kopia zapasowa |

```yaml
services:
  web:
    build:
      context: https://github.com/SzymonEls/NAZWA.git#main
    container_name: ${INSTANCE_NAME:-NAZWA}   # to też host, z którym łączy się nginx
    restart: unless-stopped
    user: "0:0"
    volumes:
      - ./instance:/app/instance
    networks:
      - reverse_proxy

networks:
  reverse_proxy:
    driver: bridge
    external: true
```

```bash
#!/bin/bash
set -e
docker compose build --no-cache
docker compose up -d --force-recreate
```

- Nie używaj `docker compose down` przed budowaniem: strona znika na ten czas, a nieudane budowanie zostawia ją wyłączoną.
- Nie publikuj portów, bo nginx jest w tej samej sieci `reverse_proxy`.
- `./.env` czyta tylko Compose, `./instance/.env` czyta aplikacja. Zaznacz to w komentarzu, bo łatwo je pomylić.
- Wszystkie trwałe dane muszą leżeć w wolumenie. Obraz jest wymieniany przy każdym wdrożeniu.
- Budowanie z GitHuba bez dodatkowej konfiguracji działa tylko dla publicznego repozytorium. Przy prywatnym powiedz o tym, zanim użytkownik zacznie wdrażać.

### Pierwsze uruchomienie na serwerze

Serwer obsługuje użytkownik. Podaj mu gotowe kroki z wypełnioną nazwą i zapytaj o domenę, jeśli jej nie znasz:

1. Katalog instancji z `docker-compose.yml` i wykonywalnym `update.sh`, potem `./update.sh`.
2. Hasło z logów: `docker compose logs web`.
3. Wpis w konfiguracji `container-updater`: `repo` z `#main` i `path` do katalogu, a potem jego restart, bo nie wczytuje jej ponownie sam.
4. Konfiguracja nginx i jego przeładowanie:

```nginx
server {
    listen 443 ssl;
    server_name NAZWA.DOMENA;

    ssl_certificate     /etc/nginx/ssl/live/DOMENA/fullchain.pem;
    ssl_certificate_key /etc/nginx/ssl/live/DOMENA/privkey.pem;

    resolver 127.0.0.11 valid=10s;
    set $upstream NAZWA:8000;          # nazwa kontenera TEJ aplikacji
    client_max_body_size 100m;         # nie mniej niż limit w aplikacji

    proxy_set_header Host              $host;
    proxy_set_header X-Real-IP         $remote_addr;
    proxy_set_header X-Forwarded-For   $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
    proxy_read_timeout 120s;

    location / {
        proxy_pass http://$upstream;
    }

    location /mcp/ {                   # tylko gdy aplikacja ma MCP
        access_log off;
        proxy_pass http://$upstream;
    }
}
```

Gdy użytkownik wklei własną konfigurację, sprawdź przede wszystkim, czy `$upstream` nie wskazuje innej aplikacji, z której ją skopiowano.

## Zanim powiesz, że gotowe

- Testy przechodzą, a główne ścieżki działają w przeglądarce na szerokim i wąskim ekranie.
- Przy wdrożeniu: start na pustym `instance/`, ponowny start na istniejącej bazie i logowanie hasłem z logów działają. Bez Dockera na Macu uruchom sam `docker-entrypoint.sh` w tymczasowym katalogu i powiedz, że obrazu nie zbudowano.
- Powiedz wprost, czego nie sprawdzono.

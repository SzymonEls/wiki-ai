---
name: aplikacje-webowe
description: Zasady wdrażania i MCP w aplikacjach webowych użytkownika - Docker budowany z GitHuba, wspólna lokalna sieć Dockera reverse_proxy, nginx, update.sh, container-updater i konektor MCP dla Claude. Użyj go zawsze, gdy użytkownik tworzy nową aplikację webową ORAZ przy każdej zmianie w istniejącej - nowa lub zmieniona funkcja, pole, ekran, usunięcie czegoś, zmiana bazy, ustawień lub zależności - bo zmiana zwykle wymaga też aktualizacji narzędzi MCP i musi się bezpiecznie wdrożyć. Użyj go też przy stawianiu na serwerze, konfiguracji nginx lub Compose i dodawaniu MCP, nawet jeśli użytkownik nie wspomina o MCP ani wdrożeniu. Nie służy do motywów i wtyczek sklepów, rozszerzeń przeglądarki ani jednorazowych skryptów.
---

# Aplikacje webowe: wdrożenie i MCP

Skill mówi tylko, jak aplikacja trafia na serwer i jak korzysta z niej Claude. Technologie, wygląd i zakres wynikają z prośby i z samego projektu.

Wzorem jest repozytorium `wiki-ai` (`~/Documents/GitHub/wiki-ai` lub `https://github.com/SzymonEls/wiki-ai`). Pliki wdrożeniowe i `wiki/mcp.py` przeczytaj tam i dostosuj, zamiast pisać od zera.

- **Nowa aplikacja:** przygotuj wdrożenie, a MCP wtedy, gdy ma z niej korzystać Claude. Jeśli to nie wynika z prośby, zapytaj.
- **Istniejąca aplikacja:** najpierw przeczytaj jej `CLAUDE.md`, checklisty, pliki wdrożeniowe i kod MCP. Jej zasady są ważniejsze od tego opisu. Różnic nie poprawiaj przy okazji, tylko o nich powiedz. Potem przejdź „Przy każdej zmianie”.

## Przy każdej zmianie

**MCP**, jeśli aplikacja je ma. Claude ma widzieć i móc zmienić przez MCP to samo, co użytkownik w aplikacji. Zaktualizuj MCP w tej samej zmianie co funkcję, bez osobnej prośby:

- Nowe pole: dodaj je do wyniku narzędzi, które pokazują ten obiekt, i do parametrów tych, które go tworzą lub zmieniają.
- Nowa czynność: rozszerz pasujące narzędzie, a nowe dodaj tylko wtedy, gdy żadne nie pasuje.
- Zmiana działania lub usunięcie: popraw albo usuń narzędzie, jego opis i instrukcje serwera MCP. Nieaktualny opis wprowadza Claude w błąd.
- Użyj tej samej logiki i tych samych uprawnień, co interfejs, zamiast pisać je drugi raz. Danych prywatnych lub ukrytych przed Claude nie ujawniaj przez nowe pole.
- Dodaj test narzędzia: poprawne użycie, błędne dane i brak uprawnień.

Funkcje czysto wizualne (np. motyw) nie potrzebują narzędzia. Logowania, haseł i zarządzania dostępami nie wystawiaj przez MCP. Jeśli pomijasz MCP, napisz dlaczego.

**Wdrożenie:**

- Zmiana bazy musi się sama wykonać przy starcie kontenera na istniejących danych. Sprawdź ją na bazie w starym układzie, nie tylko na pustej.
- Nowe ustawienie ma bezpieczną wartość domyślną i wpis w `instance/.env.example`, bo serwer ma stary `.env`.
- Nowa zależność jest przypięta (`==`) w `requirements.txt`.
- Nowe trwałe pliki leżą w wolumenie, inaczej znikną przy następnym wdrożeniu.
- Zmiana w `docker-compose.yml` lub `update.sh` nie trafia na serwer sama, bo leżą tam ich kopie. Powiedz użytkownikowi, co ma podmienić.

Wypchnięcie na `main` wdraża aplikację. Rób to na prośbę i po przejściu testów. Zakończ informacją, co zmieniło się w MCP i czy trzeba coś zrobić na serwerze.

## Jak działa wdrożenie

```
push na main → container-updater → update.sh → obraz budowany z GitHuba → nowy kontener
internet → nginx (HTTPS) → sieć reverse_proxy → kontener:8000
```

Na serwerze nie ma sklonowanego repozytorium. W katalogu instancji leżą `docker-compose.yml`, `update.sh` i dane (`instance/`).

### Lokalna sieć `reverse_proxy`

Nginx i wszystkie aplikacje są w jednej wspólnej, lokalnej sieci Dockera o nazwie `reverse_proxy`. Nginx łączy się z aplikacją po nazwie kontenera na porcie 8000, więc aplikacja nie jest dostępna z internetu z pominięciem nginx i HTTPS.

- Sieć istnieje poza projektami, dlatego w Compose jest `external: true`. Tworzy się ją raz na serwer: `docker network create reverse_proxy`.
- Bez niej `docker compose up` kończy się błędem, a kontener spoza niej daje w nginx 502.
- Nie dodawaj `ports:`. Wszystkie aplikacje mogą używać portu 8000, bo rozróżnia je nazwa kontenera.
- `container_name` musi być stały i niepowtarzalny, bo jest adresem w tej sieci. Zmiana nazwy wymaga zmiany w nginx.
- Kontener nginx też musi być w tej sieci. Adres `127.0.0.11` w jego konfiguracji to DNS Dockera, dzięki któremu znajduje kontener także po jego wymianie.
- Bazę danych lub inną usługę pomocniczą trzymaj w osobnej, wewnętrznej sieci projektu. Do `reverse_proxy` należy tylko kontener webowy.

### Pliki w repozytorium

| Plik | Zasady |
|---|---|
| `Dockerfile` | gunicorn na `0.0.0.0:8000`, `GUNICORN_*` z wartościami domyślnymi |
| `docker-compose.yml` | jak niżej |
| `docker-entrypoint.sh` | tworzy lub migruje bazę, losuje klucz sesji i pierwsze hasło (pokazane raz w logach), wczytuje `GUNICORN_*` z `instance/.env`, na końcu `exec "$@"`; bezpieczny przy każdym starcie |
| `update.sh` | wykonywalny, jak niżej |
| `instance/.env.example` | wszystkie ustawienia z opisem |
| `.dockerignore`, `.gitignore` | pomijają `instance/`, `.env`, `.venv/` (w Git zostaje `.env.example`) |
| `README.md` | pierwsze wdrożenie, ustawienia, kopia zapasowa |

```yaml
services:
  web:
    build:
      context: https://github.com/SzymonEls/NAZWA.git#main
    container_name: ${INSTANCE_NAME:-NAZWA}   # adres w sieci reverse_proxy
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

- Najpierw budowanie, potem podmiana: nieudane budowanie zostawia działającą starą wersję. Dlatego bez `docker compose down`. `set -e` jest potrzebne, bo container-updater ocenia wdrożenie po kodzie wyjścia.
- `./.env` czyta tylko Compose, `./instance/.env` czyta aplikacja. Zaznacz to w komentarzu, bo łatwo je pomylić.
- Za nginx aplikacja potrzebuje `ProxyFix` dla jednego proxy i ciasteczek `Secure`.
- Budowanie z GitHuba działa bez dodatkowej konfiguracji tylko dla publicznego repozytorium. Przed upublicznieniem sprawdź pliki i historię pod kątem sekretów.

### Pierwsze uruchomienie na serwerze

Serwer obsługuje użytkownik. Podaj mu gotowe kroki z wypełnioną nazwą, a o domenę zapytaj, jeśli jej nie znasz:

1. Sieć, jeśli jej jeszcze nie ma: `docker network create reverse_proxy`.
2. Katalog instancji z `docker-compose.yml` i wykonywalnym `update.sh`, potem `./update.sh`.
3. Hasło z logów: `docker compose logs web`.
4. Konfiguracja nginx (niżej) i jego przeładowanie.
5. Wpis w konfiguracji `container-updater` (`repo` z `#main`, `path` do katalogu instancji) i jego restart, bo sam jej ponownie nie wczytuje.

```nginx
server {
    listen 443 ssl;
    server_name NAZWA.DOMENA;

    ssl_certificate     /etc/nginx/ssl/live/DOMENA/fullchain.pem;
    ssl_certificate_key /etc/nginx/ssl/live/DOMENA/privkey.pem;

    resolver 127.0.0.11 valid=10s;     # DNS Dockera
    set $upstream NAZWA:8000;          # container_name TEJ aplikacji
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

W konfiguracji wklejonej przez użytkownika sprawdź przede wszystkim, czy `$upstream` nie wskazuje innej aplikacji, z której ją skopiowano.

## Jak zbudować MCP

- Bezstanowe `POST /mcp` pisane wprost we Flasku: JSON-RPC z `initialize`, `ping`, `tools/list`, `tools/call`, na `GET` i `DELETE` odpowiedź 405.
- Dwa wejścia: `Authorization: Bearer <token>` dla Claude Code i `POST /mcp/<sekret>` dla konektora claude.ai, który dzięki temu działa bez logowania.
- Dostępy tworzy się i unieważnia w aplikacji. Domyślnie nie ma żadnego.
- Adres z sekretem nie może trafiać do logów: gunicorn bez `--access-logfile`, w nginx `access_log off` dla `/mcp/`.
- Aplikacja przechowuje i podaje dane, a przetwarza je Claude. Nie dodawaj do niej wywołań modeli.
- Narzędzi ma być niewiele, z opisami, po których wiadomo, kiedy ich użyć. Oznacz te, które tylko czytają, i te, które usuwają. Usuwanie najlepiej do kosza.
- Błąd ma mówić, co poprawić. Długie wyniki dziel na części, bo claude.ai przyjmuje ok. 150 tys. znaków naraz.
- Instrukcje serwera (`instructions` w `initialize`) mówią krótko, do czego jest aplikacja i jakie ma zasady.

Po wdrożeniu nowych narzędzi adres i token konektora się nie zmieniają. Trwająca rozmowa może mieć starą listę narzędzi, więc sprawdzaj je w nowej.

## Zanim powiesz, że gotowe

- Testy przechodzą, także testy MCP, a zmienioną funkcję wywołano przez MCP na lokalnej, testowej bazie.
- Przy zmianach we wdrożeniu działa start na pustym `instance/` i ponowny start na istniejącej bazie. Bez Dockera na Macu uruchom sam `docker-entrypoint.sh` na kopii w tymczasowym katalogu i powiedz, że obrazu nie zbudowano.
- Powiedz wprost, czego nie sprawdzono.

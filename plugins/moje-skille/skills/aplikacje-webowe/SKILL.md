---
name: aplikacje-webowe
description: Zasady wdrażania i MCP w aplikacjach webowych użytkownika (docker-compose z siecią reverse_proxy, obraz z GitHuba, foldery z danymi, update.sh, MCP z kluczem w linku). Użyj go przy tworzeniu nowej aplikacji webowej oraz przy każdej zmianie w istniejącej, np. nowej, zmienionej lub usuniętej funkcji, nawet jeśli użytkownik nie wspomina o wdrożeniu ani MCP.
---

# Aplikacje webowe

Wzór: repozytorium `wiki-ai` (`~/Documents/GitHub/wiki-ai` lub `https://github.com/SzymonEls/wiki-ai`). W istniejącej aplikacji trzymaj się jej układu.

## docker-compose.yml

```yaml
services:
  web:
    build:
      context: https://github.com/SzymonEls/NAZWA.git#main
    container_name: NAZWA
    restart: unless-stopped
    user: "0:0"
    volumes:
      - ./instance:/app/instance
    networks:
      - reverse_proxy

networks:
  reverse_proxy:
    external: true
```

- **Sieć `reverse_proxy`:** wspólna, lokalna sieć Dockera, w której nginx łączy się z aplikacją po adresie `NAZWA:8000`. Dlatego nazwa kontenera jest stała i inna dla każdej aplikacji. Sieć już istnieje na serwerze (na nowym: `docker network create reverse_proxy`).
- **Porty:** aplikacja w kontenerze zawsze słucha na `0.0.0.0:8000`. Nie dodawaj `ports:`, bo nginx wchodzi przez sieć, a wystawiony port omijałby HTTPS i mógłby kolidować z innymi aplikacjami. Ten sam port 8000 w wielu aplikacjach nie przeszkadza, bo rozróżnia je nazwa kontenera. Lokalnie na Macu uruchamiaj na `127.0.0.1` z wolnym portem, innym niż 5000 (zajmuje go AirPlay).
- **GitHub jako kontekst:** obraz buduje się prosto z repozytorium, więc na serwerze wystarczą `docker-compose.yml` i `update.sh`. Repozytorium musi być publiczne.
- **Dane w podpiętych folderach:** wszystko, co ma przetrwać aktualizację (baza, wgrane pliki, `.env`), leży w folderze obok `docker-compose.yml`, a nie w obrazie. Brakujący folder Docker tworzy sam, jako root, stąd `user: "0:0"`, żeby aplikacja mogła w nim pisać. Podpinaj foldery, nie pojedyncze pliki: w miejscu brakującego pliku Docker utworzyłby folder. Aplikacja ma sama utworzyć w nim bazę i podfoldery przy pierwszym starcie.

## update.sh

Wykonywalny plik uruchamiany na serwerze automatycznie po każdym nowym commicie na `main`:

```bash
#!/bin/bash
set -e
docker compose build --no-cache
docker compose up -d --force-recreate
```

Zmiany w `docker-compose.yml` i `update.sh` użytkownik musi sam przenieść na serwer. Powiedz mu o nich.

## MCP

- Claude może przez MCP zrobić wszystko to, co użytkownik w aplikacji. Wyjątkiem są logowanie, hasła i klucze dostępu.
- Działa przez link z kluczem: `POST /mcp/<klucz>`, bez logowania, żeby dało się go dodać jako konektor w claude.ai. Klucz tworzy się i unieważnia w aplikacji i nie może trafiać do logów. Wzór: `wiki/mcp.py`.
- Przy każdej dodanej, zmienionej lub usuniętej funkcji od razu zaktualizuj narzędzia MCP, ich opisy i testy, bez osobnej prośby.

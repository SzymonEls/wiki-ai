#!/bin/bash
# Wdrożenie nowej wersji – uruchamia go container-updater po nowym commicie na GitHubie
# (albo ręcznie: ./update.sh). Obraz buduje się z GitHuba (context w docker-compose.yml),
# więc --no-cache zawsze pobiera najnowszy kod. Dane w ./instance zostają.
set -e
# Najpierw budowanie, potem podmiana kontenera – strona nie znika na czas budowania,
# a nieudane budowanie zostawia działającą starą wersję.
docker compose build --no-cache
docker compose up -d --force-recreate

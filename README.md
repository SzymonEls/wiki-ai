# Wiki

External memory for Claude: folders containing Markdown pages and files of any type, with change
history and search. You use it through the browser, Claude through MCP. The wiki only stores and
serves content; interpreting it is up to Claude.

![A wiki page with the folder tree, formulas, a table and code](docs/screenshot.png)

The interface is in Polish.

## Running locally

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt pytest
.venv/bin/python manage.py password
.venv/bin/python manage.py run        # http://127.0.0.1:5055
.venv/bin/pytest
```

## On a server (Docker)

Same setup as Productivity App and the diagnostic station: a single container (gunicorn on port 8000)
behind nginx, with data in a directory mounted as a volume. The image is built straight from GitHub, so
there is no clone of the repository on the server. The instance directory contains only
`docker-compose.yml`, `update.sh` and `instance/`, which is created automatically.

```bash
docker network create reverse_proxy          # once per server, if it doesn't exist yet
mkdir -p /srv/projects/wiki-ai && cd /srv/projects/wiki-ai
curl -fsSLO https://raw.githubusercontent.com/SzymonEls/wiki-ai/main/docker-compose.yml
curl -fsSLO https://raw.githubusercontent.com/SzymonEls/wiki-ai/main/update.sh
chmod +x update.sh
./update.sh
docker logs wiki-ai                           # on first start: the generated password
docker exec -it wiki-ai python manage.py password   # set your own password
```

The container does not publish a port. Nginx, on the `reverse_proxy` network, reaches it by name:

```nginx
server {
    server_name wiki.example.com;
    client_max_body_size 100m;               # largest file, same as WIKI_MAX_MB
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;

    location / {
        proxy_pass http://wiki-ai:8000;
    }
    # The claude.ai connector URL contains a secret, so it should not end up in the logs.
    location /mcp/ {
        access_log off;
        proxy_pass http://wiki-ai:8000;
    }
    # listen 443 ssl; … certificate (e.g. certbot)
}
```

The wiki requires HTTPS: logging in over plain http will not work.

### Updates (`update.sh` + container-updater)

`update.sh` builds the image from scratch from the latest commit on GitHub and only then replaces the
container, so if the build fails, the old version keeps running. Data in `./instance` is preserved.

Manually: `./update.sh`. Automatically: [container-updater](https://github.com/SzymonEls/container-updater)
runs it after every new commit – just add the project to `config/updater.yaml`:

```yaml
projects:
  wiki-ai:
    repo: https://github.com/SzymonEls/wiki-ai.git#main
    path: /srv/projects/wiki-ai
```

### Backups

All data lives in `./instance`. `backup` makes a consistent copy of a running wiki, and `export` writes
the tree out as ordinary folders:

```bash
docker exec wiki-ai python manage.py backup /app/instance/backup
docker exec wiki-ai python manage.py export /app/instance/export
```

## Connecting Claude

In the **Dostęp** (Access) tab, create a separate access for each client. You choose which folder it can
see and whether it can write. Once created, you get a URL for claude.ai and a ready-made command for
Claude Code.

- **Claude Code:** paste the command, and add something like this to `~/.claude/CLAUDE.md`:

  > My wiki (MCP `wiki`) describes my Mac, my server and my own scripts. Before you start looking into
  > how something is configured, check it. When you add or change a script, service or configuration,
  > update the relevant page.

- **A claude.ai project:** add a custom connector with that URL, and put something like this in the
  project instructions:

  > The materials are in the wiki, in the Algebra folder. At the start of the conversation, load all of
  > it with read_folder.

A folder's `README` page is sent to Claude together with the file list, so describe local rules there.

## Uploading files from a script

`PUT /api/files/<path>` with the header `Authorization: Bearer <token>` and the file as the request body.
Non-ASCII characters in the path (such as Polish letters) must be percent-encoded.

## Settings

Environment variables or an `instance/.env` file (template: `instance/.env.example`).

| Variable | Default | Meaning |
|---|---|---|
| `WIKI_DATA` | `instance/` | directory for the database and files |
| `WIKI_PRODUCTION` | off | `1` when behind a reverse proxy with HTTPS (the Docker image sets this itself) |
| `WIKI_TZ` | `Europe/Warsaw` | time zone of the dates shown to Claude |
| `WIKI_MAX_MB` | `100` | largest file |
| `WIKI_LONG_PDF` | `40` | a PDF longer than this (in pages) is not loaded with the whole folder, only searched |
| `WIKI_FETCH_HOSTS` | `apps.usos.pwr.edu.pl` | servers (comma-separated) from which Claude can save a PDF by link |
| `PORT` | `5055` | local port |

## Code

- `wiki/store.py` – tree, versions, trash, search; the only place with content SQL
- `wiki/mcp.py` – Claude's tools, `wiki/api.py` – API for the site and scripts, `wiki/auth.py` – password and tokens
- `wiki/static/js/` – the interface as JS modules, no build step
- `frontend/` – source of `wiki/static/vendor/`; after changing libraries: `npm install && npm run build`

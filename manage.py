"""
python manage.py run                 serwer lokalny na http://127.0.0.1:5055
python manage.py init                tworzy bazę; nowej wiki losuje hasło i je wypisuje
python manage.py password            ustawia hasło (pyta albo bierze WIKI_PASSWORD)
python manage.py backup KATALOG      kopia bazy i plików; bezpieczna przy działającej wiki
python manage.py export KATALOG      całe drzewo jako zwykłe foldery, .md i pliki
"""

import getpass
import os
import secrets
import shutil
import sys
from pathlib import Path

from wiki import create_app
from wiki.auth import set_password
from wiki.store import Store, WikiError


def main(command="", target=None):
    app = create_app()
    if command == "run":
        app.run(host="127.0.0.1", port=int(os.environ.get("PORT", 5055)), threaded=True)
        return
    store = Store(app.config["DATA_DIR"])
    if command == "init":
        if not store.setting("password"):
            password = secrets.token_urlsafe(12)
            set_password(store, password)
            print("=" * 66)
            print(f" Pierwsze uruchomienie. Hasło do wiki: {password}")
            print(" Zapisz je – nie pojawi się ponownie. Zmiana: python manage.py password")
            print("=" * 66)
    elif command == "password":
        set_password(store, os.environ.get("WIKI_PASSWORD") or getpass.getpass("Nowe hasło: "))
        print("Hasło ustawione.")
    elif command == "backup" and target:
        out = Path(target)
        out.mkdir(parents=True, exist_ok=True)
        fresh = out / "wiki.db.new"
        fresh.unlink(missing_ok=True)
        store.db.execute("VACUUM INTO ?", (str(fresh),))
        fresh.replace(out / "wiki.db")
        shutil.copytree(store.blobs, out / "blobs", dirs_exist_ok=True)
        print(f"Kopia w {out}")
    elif command == "export" and target:
        export(store, None, Path(target))
        print(f"Eksport w {target}")
    else:
        sys.exit(__doc__)


def export(store, parent_id, folder):
    folder.mkdir(parents=True, exist_ok=True)
    for node in store.children(parent_id):
        if node["kind"] == "folder":
            export(store, node["id"], folder / node["name"])
            continue
        version = store.current(node["id"])
        if node["kind"] == "page":
            name = node["name"] if node["name"].endswith(".md") else node["name"] + ".md"
            (folder / name).write_text(version["body"])
        else:
            shutil.copyfile(store.blob_path(version["sha"]), folder / node["name"])


if __name__ == "__main__":
    try:
        main(*sys.argv[1:3])
    except WikiError as error:
        sys.exit(str(error))

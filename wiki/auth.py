"""
Dwa rodzaje dostępu: hasło właściciela (sesja w przeglądarce) i tokeny
(Claude, skrypty). Token to losowy sekret z nazwą, folderem i prawem zapisu;
w bazie leży tylko jego skrót.
"""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from flask import Blueprint, g, redirect, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash

from . import get_store
from .store import OWNER, Access, WikiError, clean_name, now

bp = Blueprint("auth", __name__)
MAX_FAILURES, FAILURE_WINDOW = 10, timedelta(minutes=15)


def set_password(store, password):
    if len(password) < 10:
        raise WikiError("Hasło musi mieć co najmniej 10 znaków.")
    store.setting("password", generate_password_hash(password))
    store.setting("session_epoch", secrets.token_hex(8))  # wylogowuje wszystkie sesje


def logged_in():
    epoch = get_store().setting("session_epoch")
    return bool(epoch) and session.get("epoch") == epoch


def token_access(secret):
    if not secret:
        return None
    store = get_store()
    row = store.db.execute(
        "SELECT * FROM tokens WHERE hash = ?", (hashlib.sha256(secret.encode()).hexdigest(),)
    ).fetchone()
    if row is None:
        return None
    store.db.execute("UPDATE tokens SET last_used_at = ? WHERE id = ?", (now(), row["id"]))
    return Access(author=row["name"], scope_id=row["scope_id"], can_write=bool(row["can_write"]))


def bearer():
    scheme, _, secret = request.headers.get("Authorization", "").partition(" ")
    return secret.strip() if scheme.lower() == "bearer" else ""


def owner_only():
    """Dla API strony. Nagłówek X-Wiki zamyka drogę formularzom z obcych stron."""
    if not logged_in():
        raise WikiError("Zaloguj się.", 401)
    if request.method not in ("GET", "HEAD") and request.headers.get("X-Wiki") != "1":
        raise WikiError("Brak nagłówka X-Wiki.", 403)
    g.access = Access()


def create_token(store, name, scope_id, can_write):
    name = clean_name(name)
    if name.lower() == OWNER.lower():
        raise WikiError("Ta nazwa jest zajęta przez Ciebie.")
    if store.db.execute("SELECT 1 FROM tokens WHERE name = ?", (name,)).fetchone():
        raise WikiError(f"Dostęp „{name}” już istnieje.", 409)
    if scope_id is not None and store.get(scope_id)["kind"] != "folder":
        raise WikiError("Zakresem może być tylko folder.")
    secret = secrets.token_urlsafe(32)
    store.db.execute(
        "INSERT INTO tokens (name, hash, scope_id, can_write, created_at) VALUES (?,?,?,?,?)",
        (name, hashlib.sha256(secret.encode()).hexdigest(), scope_id, int(bool(can_write)), now()),
    )
    return secret


@bp.get("/login")
def login_page():
    if logged_in():
        return redirect("/")
    return render_template("login.html", ready=bool(get_store().setting("password")))


@bp.post("/login")
def login():
    store, ip = get_store(), request.remote_addr or "?"
    since = (datetime.now(timezone.utc) - FAILURE_WINDOW).isoformat()
    store.db.execute("DELETE FROM login_failures WHERE at < ?", (since,))
    failures = store.db.execute("SELECT count(*) FROM login_failures WHERE ip = ?", (ip,)).fetchone()[0]
    if failures >= MAX_FAILURES:
        return render_template("login.html", ready=True, error="Za dużo prób. Spróbuj za kwadrans."), 429
    stored = store.setting("password")
    if not stored or not check_password_hash(stored, request.form.get("password", "")):
        store.db.execute("INSERT INTO login_failures VALUES (?, ?)", (ip, now()))
        return render_template("login.html", ready=bool(stored), error="Nieprawidłowe hasło."), 401
    session.clear()
    session.permanent = True
    session["epoch"] = store.setting("session_epoch")
    return redirect("/")


@bp.post("/logout")
def logout():
    owner_only()
    session.clear()
    return "", 204

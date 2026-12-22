"""Składa aplikację. Ustawienia: patrz README (zmienne WIKI_*, też z instance/.env)."""

import os
import secrets
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from flask import Flask, g, jsonify, request
from werkzeug.middleware.proxy_fix import ProxyFix

from .store import Store, WikiError

CSP = (
    "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
    "img-src 'self' data: blob:; font-src 'self'; object-src 'none'; base-uri 'none'; "
    "form-action 'self'; frame-ancestors 'none'"
)


def create_app(data_dir=None, **config):
    app = Flask(__name__)
    data = Path(data_dir or os.environ.get("WIKI_DATA") or Path(__file__).parent.parent / "instance")
    load_dotenv(data / ".env")  # nie nadpisuje zmiennych już ustawionych
    production = os.environ.get("WIKI_PRODUCTION") == "1"

    store = Store(data)
    store.init()
    key = store.setting("secret_key") or store.setting("secret_key", secrets.token_hex(32))
    store.close()

    app.config.update(
        DATA_DIR=data,
        SECRET_KEY=key,
        TIMEZONE=os.environ.get("WIKI_TZ", "Europe/Warsaw"),
        MAX_CONTENT_LENGTH=int(os.environ.get("WIKI_MAX_MB", "100")) * 1024 * 1024,
        SESSION_COOKIE_NAME="wiki_session",
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=production,
        PERMANENT_SESSION_LIFETIME=timedelta(days=90),
    )
    app.config.update(config)
    app.json.ensure_ascii = False
    if production:
        # Dokładnie jeden reverse proxy (nginx) przed aplikacją.
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    from . import api, auth, mcp

    app.register_blueprint(auth.bp)
    app.register_blueprint(api.bp)
    app.register_blueprint(mcp.bp)

    @app.teardown_appcontext
    def close_store(_error):
        opened = g.pop("store", None)
        if opened is not None:
            opened.close()

    @app.errorhandler(WikiError)
    def wiki_error(error):
        return jsonify(error=str(error), **error.extra), error.status

    @app.errorhandler(413)
    def too_big(_error):
        limit = app.config["MAX_CONTENT_LENGTH"] // 1024 // 1024
        return jsonify(error=f"Plik jest większy niż {limit} MB."), 413

    @app.after_request
    def headers(response):
        response.headers.setdefault("Content-Security-Policy", CSP)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.path.startswith(("/api/", "/mcp")):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    return app


def get_store():
    if "store" not in g:
        from flask import current_app

        g.store = Store(current_app.config["DATA_DIR"])
    return g.store

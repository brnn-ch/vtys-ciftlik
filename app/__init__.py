import logging
import os
from datetime import timedelta

from flask import Flask, render_template
from flask_wtf.csrf import CSRFProtect

from app import auth, views
from app.db import read_setting

csrf = CSRFProtect()

# Pages only load files from this site: no external scripts, fonts or frames.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)


def create_app(test_config=None):
    # Login and error events go to the console (no passwords are logged).
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    app = Flask(__name__)
    app.config.update(
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        # Secure cookies need HTTPS; the local development server runs on HTTP.
        SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "no").lower() == "yes",
        PERMANENT_SESSION_LIFETIME=timedelta(hours=2),
        MAX_CONTENT_LENGTH=1024 * 1024,
    )
    if test_config:
        app.config.update(test_config)
    for name in ("SECRET_KEY", "ADMIN_USER", "ADMIN_PASSWORD_HASH"):
        if not app.config.get(name):
            app.config[name] = read_setting(name)

    csrf.init_app(app)
    app.extensions["login_limiter"] = auth.LoginLimiter()
    app.register_blueprint(auth.bp)
    app.before_request(auth.require_login)
    app.register_blueprint(views.bp)
    app.teardown_appcontext(views.close_db)

    @app.after_request
    def set_security_headers(response):
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "same-origin"
        return response

    @app.errorhandler(404)
    def not_found(error):
        return render_template(
            "error.html",
            message="Aradığın sayfa yok.",
            hint="Bağlantı eski olabilir ya da kayıt silinmiş olabilir.",
        ), 404

    @app.errorhandler(500)
    def server_error(error):
        # Details stay in the log; the user never sees a stack trace or SQL.
        return render_template(
            "error.html", message="Beklenmeyen bir hata oldu. Tekrar dene."
        ), 500

    return app

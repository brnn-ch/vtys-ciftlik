import logging
import os
from datetime import timedelta

from flask import Flask, redirect, render_template, request
from flask_wtf.csrf import CSRFProtect
from werkzeug.middleware.proxy_fix import ProxyFix

from app import auth, views
from app.db import DatabaseUnavailable, read_setting

csrf = CSRFProtect()

# Pages only load files from this site: no external scripts, fonts or frames.
CONTENT_SECURITY_POLICY = (
    "default-src 'self'; img-src 'self' data:; object-src 'none'; "
    "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
)

WAKE_RELOAD_SECONDS = 10


def use_https_only(app):
    """Sends HTTP visitors to HTTPS. The proxy ends the HTTPS connection, so
    the visitor's real protocol and address come from its headers."""
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)

    @app.before_request
    def redirect_to_https():
        if not request.is_secure:
            return redirect(request.url.replace("http://", "https://", 1), 301)

    @app.after_request
    def set_hsts(response):
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response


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
    for name in ("GUEST_USER", "GUEST_PASSWORD_HASH"):
        app.config.setdefault(name, os.getenv(name, "").strip())
    auth.check_accounts(app.config)

    # Secure cookies mean the site is published behind an HTTPS proxy.
    if app.config["SESSION_COOKIE_SECURE"]:
        auth.reject_weak_passwords(app.config)
        use_https_only(app)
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

    @app.errorhandler(DatabaseUnavailable)
    def database_unavailable(error):
        # After a failed form the page must not reload: that would lose the form.
        reload = error.waking and request.method == "GET"
        if not error.waking:
            message = "Veri tabanına ulaşılamıyor."
            hint = "Biraz sonra tekrar dene."
        elif reload:
            message = "Veri tabanı uyanıyor."
            hint = "Uzun süre kullanılmayınca duruyor. Sayfa birazdan kendiliğinden açılır."
        else:
            message = "Veri tabanı uyanıyor, işlem yapılmadı."
            hint = "Bir dakika sonra tarayıcıda geri dönüp formu tekrar gönder."
        page = render_template("error.html", message=message, hint=hint)
        headers = {"Refresh": str(WAKE_RELOAD_SECONDS)} if reload else {}
        return page, 503, headers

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

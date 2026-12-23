import hmac
import logging
import re
import time
from collections import defaultdict, deque

from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from flask_wtf import FlaskForm
from werkzeug.security import check_password_hash
from wtforms import PasswordField, StringField
from wtforms.validators import DataRequired, Length

bp = Blueprint("auth", __name__)
log = logging.getLogger(__name__)

WEAK_PASSWORDS = ("1", "123", "1234", "12345", "123456", "12345678", "parola", "admin")

ADDRESS_WITH_PORT = re.compile(r"\[?([0-9.]+|[0-9A-Fa-f:.]+(?=\]))\]?:\d+")

PUBLIC_ENDPOINTS = {"auth.login", "static"}


class LoginForm(FlaskForm):
    username = StringField("Kullanıcı adı", validators=[DataRequired(), Length(max=50)])
    password = PasswordField("Parola", validators=[DataRequired(), Length(max=200)])


class LoginLimiter:
    def __init__(self, max_failures=5, window_seconds=15 * 60, clock=time.monotonic):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.clock = clock
        self.failures = defaultdict(deque)

    def _recent(self, key):
        attempts = self.failures[key]
        while attempts and self.clock() - attempts[0] > self.window_seconds:
            attempts.popleft()
        return attempts

    def is_blocked(self, *keys):
        return any(len(self._recent(key)) >= self.max_failures for key in keys)

    def record_failure(self, *keys):
        for key in keys:
            self._recent(key).append(self.clock())

    def reset(self, *keys):
        for key in keys:
            self.failures.pop(key, None)


def accounts(config):
    found = {config["ADMIN_USER"]: config["ADMIN_PASSWORD_HASH"]}
    if config["GUEST_USER"]:
        found[config["GUEST_USER"]] = config["GUEST_PASSWORD_HASH"]
    return found


def check_accounts(config):
    user, password_hash = config["GUEST_USER"], config["GUEST_PASSWORD_HASH"]
    if bool(user) != bool(password_hash):
        raise RuntimeError("GUEST_USER ve GUEST_PASSWORD_HASH birlikte doldurulmalı.")
    if user and user.lower() == config["ADMIN_USER"].lower():
        raise RuntimeError("GUEST_USER, ADMIN_USER ile aynı olamaz.")


def reject_weak_passwords(config):
    for user, password_hash in accounts(config).items():
        if any(check_password_hash(password_hash, p) for p in (*WEAK_PASSWORDS, user)):
            raise RuntimeError(
                f"{user} hesabının parolası çok zayıf. Site bu parolayla yayınlanamaz."
            )


def client_ip():
    address = request.remote_addr or ""
    match = ADDRESS_WITH_PORT.fullmatch(address)
    return match.group(1) if match else address


def credentials_match(username, password):
    config = current_app.config
    password_hash, user_ok = config["ADMIN_PASSWORD_HASH"], False
    for user, user_hash in accounts(config).items():
        if hmac.compare_digest(username.encode(), user.encode()):
            password_hash, user_ok = user_hash, True
    return check_password_hash(password_hash, password) and user_ok


def require_login():
    if session.get("user") and session["user"] not in accounts(current_app.config):
        session.clear()
    if request.endpoint in PUBLIC_ENDPOINTS or session.get("user"):
        return None
    return redirect(url_for("auth.login"))


@bp.route("/giris", methods=["GET", "POST"])
def login():
    form = LoginForm()
    limiter = current_app.extensions["login_limiter"]
    if form.validate_on_submit():
        username = form.username.data.strip()
        ip = client_ip()
        keys = (f"ip:{ip}", f"user:{username.lower()}")
        if limiter.is_blocked(*keys):
            log.warning("Login blocked after too many failures: ip=%s", ip)
            flash(
                "Çok fazla hatalı deneme yapıldı. 15 dakika sonra tekrar dene.", "error"
            )
            return render_template("login.html", form=form), 429
        if credentials_match(username, form.password.data):
            limiter.reset(*keys)
            session.clear()
            session["user"] = username
            session.permanent = True
            log.info("Login succeeded: ip=%s", ip)
            return redirect(url_for("records.index"))
        limiter.record_failure(*keys)
        log.warning("Login failed: ip=%s", ip)
        flash("Kullanıcı adı ya da parola hatalı.", "error")
        return render_template("login.html", form=form), 401
    return render_template("login.html", form=form)


@bp.route("/cikis", methods=["POST"])
def logout():
    session.clear()
    flash("Çıkış yapıldı.", "info")
    return redirect(url_for("auth.login"))

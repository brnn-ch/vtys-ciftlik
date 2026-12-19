import hmac
import logging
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

# Pages anyone can open without logging in.
PUBLIC_ENDPOINTS = {"auth.login", "static"}


class LoginForm(FlaskForm):
    username = StringField("Kullanıcı adı", validators=[DataRequired(), Length(max=50)])
    password = PasswordField("Parola", validators=[DataRequired(), Length(max=200)])


class LoginLimiter:
    """Counts failed logins per key (IP or username) inside a time window.

    Kept in memory: the app runs as a single process on one machine, so a
    shared store such as Redis is not needed.
    """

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


def credentials_match(username, password):
    expected_user = current_app.config["ADMIN_USER"]
    password_hash = current_app.config["ADMIN_PASSWORD_HASH"]
    # The hash check always runs, so a wrong username takes as long as a
    # wrong password and does not reveal which one was wrong.
    password_ok = check_password_hash(password_hash, password)
    user_ok = hmac.compare_digest(username.encode(), expected_user.encode())
    return user_ok and password_ok


def require_login():
    if request.endpoint in PUBLIC_ENDPOINTS or session.get("user"):
        return None
    return redirect(url_for("auth.login"))


@bp.route("/giris", methods=["GET", "POST"])
def login():
    form = LoginForm()
    limiter = current_app.extensions["login_limiter"]
    if form.validate_on_submit():
        username = form.username.data.strip()
        keys = (f"ip:{request.remote_addr}", f"user:{username.lower()}")
        if limiter.is_blocked(*keys):
            log.warning(
                "Login blocked after too many failures: ip=%s", request.remote_addr
            )
            flash(
                "Çok fazla hatalı deneme yapıldı. 15 dakika sonra tekrar dene.", "error"
            )
            return render_template("login.html", form=form), 429
        if credentials_match(username, form.password.data):
            limiter.reset(*keys)
            # A fresh session on login prevents session fixation.
            session.clear()
            session["user"] = username
            session.permanent = True
            log.info("Login succeeded: ip=%s", request.remote_addr)
            return redirect(url_for("records.index"))
        limiter.record_failure(*keys)
        log.warning("Login failed: ip=%s", request.remote_addr)
        flash("Kullanıcı adı ya da parola hatalı.", "error")
        return render_template("login.html", form=form), 401
    return render_template("login.html", form=form)


@bp.route("/cikis", methods=["POST"])
def logout():
    session.clear()
    flash("Çıkış yapıldı.", "info")
    return redirect(url_for("auth.login"))

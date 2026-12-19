"""Adds the web settings that are missing from .env.

Usage: python -m scripts.setup_env

Asks for the admin user name and password, makes a random SECRET_KEY and
appends only the settings that are not already in .env. Existing values are
never changed, and no secret is printed.
"""

import re
import secrets
from getpass import getpass
from pathlib import Path

from scripts.hash_password import make_hash

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
SETTING = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$")


def filled_settings(text):
    """Names of the settings that already have a value."""
    names = set()
    for line in text.splitlines():
        match = SETTING.match(line)
        if match and match.group(2).strip("'\""):
            names.add(match.group(1))
    return names


def missing_lines(filled, ask_user, ask_password):
    lines = []
    if "SECRET_KEY" not in filled:
        lines.append(f"SECRET_KEY={secrets.token_hex(32)}")
    if "ADMIN_USER" not in filled:
        lines.append(f"ADMIN_USER={ask_user()}")
    if "ADMIN_PASSWORD_HASH" not in filled:
        # Single quotes stop python-dotenv from reading the $ signs as variables.
        lines.append(f"ADMIN_PASSWORD_HASH='{make_hash(ask_password())}'")
    return lines


def update_env(path, ask_user, ask_password):
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    lines = missing_lines(filled_settings(text), ask_user, ask_password)
    if not lines:
        return []
    # Empty placeholders such as "ADMIN_USER=" are removed so each name
    # appears once.
    names = {line.split("=", 1)[0] for line in lines}
    kept = [
        line
        for line in text.splitlines()
        if not (SETTING.match(line) and SETTING.match(line).group(1) in names)
    ]
    path.write_text("\n".join([*kept, *lines]) + "\n", encoding="utf-8")
    return sorted(names)


def ask_user():
    while True:
        name = input("Yönetici kullanıcı adı: ").strip()
        if re.fullmatch(r"[A-Za-z0-9_.-]{3,50}", name):
            return name
        print("3-50 karakter olmalı: harf, rakam, nokta, tire ya da alt çizgi.")


def ask_password():
    while True:
        password = getpass("Yönetici parolası (en az 12 karakter): ")
        if password != getpass("Parolayı tekrar yaz: "):
            print("Parolalar aynı değil, tekrar dene.")
            continue
        try:
            make_hash(password)
        except ValueError as error:
            print(error)
            continue
        return password


def main():
    added = update_env(ENV_PATH, ask_user, ask_password)
    if added:
        print("Eklenen ayarlar: " + ", ".join(added))
    else:
        print("Bütün ayarlar zaten var, değişiklik yapılmadı.")


if __name__ == "__main__":
    main()

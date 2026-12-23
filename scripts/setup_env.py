import argparse
import re
import secrets
from getpass import getpass

from app.db import PROJECT_ROOT
from scripts.azure import AZURE_ENV_PATH, is_azure_server
from scripts.hash_password import make_hash

ENV_PATH = PROJECT_ROOT / ".env"
SETTING = re.compile(r"^\s*([A-Z_][A-Z0-9_]*)\s*=\s*(.*?)\s*$")


def filled_settings(text):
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
        lines.append(f"ADMIN_PASSWORD_HASH='{make_hash(ask_password())}'")
    return lines


def azure_lines(filled, ask_server, ask_user, ask_password):
    lines = []
    if "DB_SERVER" not in filled:
        lines.append(f"DB_SERVER={ask_server()}")
    if "DB_NAME" not in filled:
        lines.append("DB_NAME=ciftlik")
    if "COOKIE_SECURE" not in filled:
        lines.append("COOKIE_SECURE=yes")
    if "GUEST_USER" not in filled:
        lines.append(f"GUEST_USER={ask_user()}")
    if "GUEST_PASSWORD_HASH" not in filled:
        lines.append(f"GUEST_PASSWORD_HASH='{make_hash(ask_password())}'")
    return lines


def update_env(path, ask_user, ask_password, extra_lines=None):
    text = path.read_text(encoding="utf-8") if path.exists() else ""
    filled = filled_settings(text)
    lines = missing_lines(filled, ask_user, ask_password)
    if extra_lines:
        lines += extra_lines(filled)
    if not lines:
        return []
    names = {line.split("=", 1)[0] for line in lines}
    kept = [
        line
        for line in text.splitlines()
        if not (SETTING.match(line) and SETTING.match(line).group(1) in names)
    ]
    path.write_text("\n".join([*kept, *lines]) + "\n", encoding="utf-8")
    return sorted(names)


def ask_server():
    while True:
        server = input("Azure SQL sunucu adresi (….database.windows.net): ").strip()
        if is_azure_server(server):
            return server
        print("Adres .database.windows.net ile bitmeli.")


def ask_user(owner="Yönetici"):
    while True:
        name = input(f"{owner} kullanıcı adı: ").strip()
        if re.fullmatch(r"[A-Za-z0-9_.-]{3,50}", name):
            return name
        print("3-50 karakter olmalı: harf, rakam, nokta, tire ya da alt çizgi.")


def ask_password(owner="Yönetici"):
    while True:
        password = getpass(f"{owner} parolası (en az 12 karakter): ")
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--azure", action="store_true")
    if parser.parse_args().azure:
        added = update_env(
            AZURE_ENV_PATH,
            ask_user,
            ask_password,
            lambda filled: azure_lines(
                filled,
                ask_server,
                lambda: ask_user("Misafir"),
                lambda: ask_password("Misafir"),
            ),
        )
    else:
        added = update_env(ENV_PATH, ask_user, ask_password)
    if added:
        print("Eklenen ayarlar: " + ", ".join(added))
    else:
        print("Bütün ayarlar zaten var, değişiklik yapılmadı.")


if __name__ == "__main__":
    main()

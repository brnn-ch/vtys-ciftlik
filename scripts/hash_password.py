from getpass import getpass

from werkzeug.security import generate_password_hash

MIN_LENGTH = 12


def make_hash(password):
    if len(password) < MIN_LENGTH:
        raise ValueError(f"Parola en az {MIN_LENGTH} karakter olmalı.")
    return generate_password_hash(password)


def main():
    password = getpass("Yeni yönetici parolası: ")
    if password != getpass("Parolayı tekrar yaz: "):
        raise SystemExit("Parolalar aynı değil.")
    try:
        password_hash = make_hash(password)
    except ValueError as error:
        raise SystemExit(str(error)) from None
    print("Bu satırı .env dosyasına ekle:")
    print(f"ADMIN_PASSWORD_HASH='{password_hash}'")


if __name__ == "__main__":
    main()

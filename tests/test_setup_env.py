from werkzeug.security import check_password_hash

from scripts.setup_env import filled_settings, update_env

PASSWORD = "uzun-test-parolasi"


def run(path):
    return update_env(path, lambda: "yonetici", lambda: PASSWORD)


def read(path):
    return dict(
        line.split("=", 1)
        for line in path.read_text(encoding="utf-8").splitlines()
        if "=" in line
    )


def test_adds_missing_settings_and_keeps_others(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DB_NAME=ciftlik\nSECRET_KEY=\nADMIN_USER=\n", encoding="utf-8")
    added = run(env)
    assert added == ["ADMIN_PASSWORD_HASH", "ADMIN_USER", "SECRET_KEY"]
    values = read(env)
    assert values["DB_NAME"] == "ciftlik"
    assert values["ADMIN_USER"] == "yonetici"
    assert len(values["SECRET_KEY"]) == 64
    assert check_password_hash(values["ADMIN_PASSWORD_HASH"].strip("'"), PASSWORD)
    # Each name appears once: the empty placeholders were replaced.
    text = env.read_text(encoding="utf-8")
    assert text.count("SECRET_KEY=") == 1 and text.count("ADMIN_USER=") == 1


def test_existing_values_are_not_changed(tmp_path):
    env = tmp_path / ".env"
    original = "SECRET_KEY=abc\nADMIN_USER=baran\nADMIN_PASSWORD_HASH='scrypt:x'\n"
    env.write_text(original, encoding="utf-8")
    assert run(env) == []
    assert env.read_text(encoding="utf-8") == original


def test_filled_settings_ignores_empty_and_comments():
    text = "# SECRET_KEY=yorum\nSECRET_KEY=\nADMIN_USER=''\nDB_NAME=ciftlik"
    assert filled_settings(text) == {"DB_NAME"}

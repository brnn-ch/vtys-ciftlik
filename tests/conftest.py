import pytest
from werkzeug.security import generate_password_hash

from app import create_app
from app.db import get_connection

TEST_USER = "yonetici"
TEST_PASSWORD = "test-parolasi-123"
# Hashed once: scrypt is slow on purpose.
TEST_PASSWORD_HASH = generate_password_hash(TEST_PASSWORD)


@pytest.fixture(scope="session")
def conn():
    connection = get_connection()
    yield connection
    connection.close()


@pytest.fixture
def tx(conn):
    """Connection whose changes are rolled back after the test."""
    yield conn
    conn.rollback()


@pytest.fixture
def app():
    return create_app(
        {
            "TESTING": True,
            "SECRET_KEY": "test-key",
            "ADMIN_USER": TEST_USER,
            "ADMIN_PASSWORD_HASH": TEST_PASSWORD_HASH,
            "GUEST_USER": "",
            "GUEST_PASSWORD_HASH": "",
            "WTF_CSRF_ENABLED": False,
        }
    )


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def auth_client(client):
    """Test client that is already logged in."""
    client.post("/giris", data={"username": TEST_USER, "password": TEST_PASSWORD})
    return client


class SharedConnection:
    """Lets the app use the test connection without ending its transaction.

    The app commits after each save; here commit, rollback and close do
    nothing, and the fixture rolls everything back when the test ends.
    """

    def __init__(self, connection):
        self.connection = connection

    def execute(self, *args):
        return self.connection.execute(*args)

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture
def db_client(auth_client, conn, monkeypatch):
    """Logged-in client whose database changes are rolled back."""
    monkeypatch.setattr("app.views.get_connection", lambda: SharedConnection(conn))
    yield auth_client
    conn.rollback()

import os

import pytest

# Тесты не требуют PostgreSQL: SQLite в памяти. Миграции проверяются отдельно на PostgreSQL.
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")
# Многим тестам нужны две семьи; закрытую регистрацию проверяет test_auth.py
os.environ["REGISTRATION_OPEN"] = "true"


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app import models  # noqa: F401 — регистрирует таблицы в metadata
    from app.db import Base, get_engine
    from app.main import create_app

    engine = get_engine()
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with TestClient(create_app()) as c:
        yield c


def register(
    client,
    login="papa",
    password="secret-pass",
    household="Тестовая семья",
    name="Папа",
    language="ru",
):
    r = client.post(
        "/auth/register",
        json={
            "household_name": household,
            "name": name,
            "login": login,
            "password": password,
            "timezone": "Europe/Berlin",
            "language": language,
        },
    )
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def papa(client):
    return register(client)

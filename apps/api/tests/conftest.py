import os

import pytest

# Тесты каркаса не требуют PostgreSQL: SQLite в памяти хватает для SELECT 1
os.environ.setdefault("DATABASE_URL", "sqlite+pysqlite:///:memory:")


@pytest.fixture
def client():
    from fastapi.testclient import TestClient

    from app.main import create_app

    with TestClient(create_app()) as c:
        yield c

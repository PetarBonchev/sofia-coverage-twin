"""A fresh, migrated test database per test (needs the db service)."""
import uuid

import psycopg
import pytest

from sct.db.migrate import migrate
from sct.settings import database_url


@pytest.fixture
def db_url(monkeypatch):
    base = database_url()
    name = f"sct_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(base, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{name}"')
    url = base.rsplit("/", 1)[0] + "/" + name
    with psycopg.connect(url) as conn:
        migrate(conn)
    monkeypatch.setenv("DATABASE_URL", url)
    try:
        yield url
    finally:
        with psycopg.connect(base, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')


@pytest.fixture
def db(db_url):
    with psycopg.connect(db_url) as conn:
        yield conn

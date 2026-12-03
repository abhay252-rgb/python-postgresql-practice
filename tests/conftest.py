"""Shared setup for the API tests.

IMPORTANT: these tests use a SEPARATE test database, never your real one.
Create it once in pgAdmin:   CREATE DATABASE backend_practice_test;
(Your normal DB_HOST, DB_PORT, DB_USER, DB_PASSWORD from .env are reused.)
"""
import os
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from main import app, get_db

load_dotenv()

TEST_DB_NAME = os.getenv("TEST_DB_NAME", "backend_practice_test")
SCHEMA_FILE = Path(__file__).parent / "test_schema.sql"


def connect():
    return psycopg.connect(
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        dbname=TEST_DB_NAME,
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        connect_timeout=5,
    )


@pytest.fixture(scope="session", autouse=True)
def safety_check():
    # Never let the tests touch your real data.
    if "test" not in TEST_DB_NAME.lower() or TEST_DB_NAME == os.getenv("DB_NAME"):
        pytest.exit(f"Refusing to run: '{TEST_DB_NAME}' is not a safe test database name")


@pytest.fixture(scope="session")
def setup_schema():
    statements = [s.strip() for s in SCHEMA_FILE.read_text().split(";") if s.strip()]
    with connect() as conn:
        for statement in statements:
            conn.execute(statement)


@pytest.fixture()
def client(setup_schema):
    # Fresh, known data before every single test
    with connect() as conn:
        conn.execute("TRUNCATE employees, departments RESTART IDENTITY CASCADE")
        conn.execute("INSERT INTO departments (id, name) VALUES (1, 'IT'), (2, 'HR')")

    def use_test_db():
        connection = connect()
        try:
            yield connection
        finally:
            connection.close()

    app.dependency_overrides[get_db] = use_test_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()

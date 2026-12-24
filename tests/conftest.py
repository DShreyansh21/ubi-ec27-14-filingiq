import os

import pytest
from dotenv import load_dotenv
from fastapi.testclient import TestClient

from backend.main import app

load_dotenv()


@pytest.fixture(scope="session")
def client():
    return TestClient(app)


def _login(client, username, password):
    resp = client.post("/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture(scope="session")
def analyst_headers(client):
    return _login(client, "analyst", os.environ["SEED_ANALYST_PASSWORD"])


@pytest.fixture(scope="session")
def approver_headers(client):
    return _login(client, "approver", os.environ["SEED_APPROVER_PASSWORD"])
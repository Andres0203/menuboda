import itertools

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

_ids = itertools.count(1)


@pytest.fixture
def db(tmp_path):
    return tmp_path / "test.db"


@pytest.fixture
def client(db):
    with TestClient(create_app(db_path=db)) as test_client:
        yield test_client


def order_body(name="Ana", items=(("lechero", 1),), key=None):
    return {
        "client_request_id": key or f"request-{next(_ids):06d}",
        "guest_name": name,
        "items": [{"cocktail_id": c, "quantity": q} for c, q in items],
    }


def create(client, **kwargs):
    response = client.post("/api/orders", json=order_body(**kwargs))
    assert response.status_code == 201, response.text
    return response.json()["order"]

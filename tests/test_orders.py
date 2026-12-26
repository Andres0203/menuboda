"""Persistencia, idempotencia y transiciones de estado."""
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.main import create_app
from conftest import create, order_body


def state(client):
    return client.get("/api/state").json()


def test_catalog_has_six_cocktails_and_shared_ginger_ale(client):
    catalog = client.get("/api/catalog").json()
    assert len(catalog["cocktails"]) == 6
    for cocktail in catalog["cocktails"]:
        assert any(i["name"] == "Ginger ale" for i in cocktail["ingredients"])


def test_orders_and_states_survive_restart(db):
    with TestClient(create_app(db_path=db)) as first:
        a = create(first, name="Ana")
        create(first, name="Beto")
        c = create(first, name="Caro")
        first.put(f"/api/orders/{a['id']}/items/lechero/prepared", json={"prepared": 1})
        first.post(f"/api/orders/{c['id']}/cancel")
        before = state(first)
    with TestClient(create_app(db_path=db)) as second:
        assert state(second) == before


def test_retry_does_not_duplicate_even_after_restart(db):
    body = order_body(key="same-key-0001")
    with TestClient(create_app(db_path=db)) as first:
        assert first.post("/api/orders", json=body).status_code == 201
    with TestClient(create_app(db_path=db)) as second:
        retry = second.post("/api/orders", json=body)
        assert retry.status_code == 200 and retry.json()["duplicate"] is True
        assert state(second)["counts"]["preparing"] == 1
        assert state(second)["counts"]["queued"] == 0


def test_same_key_with_other_content_is_rejected(client):
    create(client, key="same-key-0002")
    response = client.post("/api/orders", json=order_body(name="Otra", key="same-key-0002"))
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "idempotency_conflict"


def test_concurrent_retries_create_one_order(client):
    service = client.app.state.service
    items = [{"cocktail_id": "rapidin", "quantity": 2}]
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: service.create("concurrent-key", "Ana", items), range(24)))
    assert sum(not duplicate for _, duplicate in results) == 1
    assert len({order["id"] for order, _ in results}) == 1


def test_single_active_order_and_automatic_advance(client):
    first, second, third = (create(client, name=n) for n in ("Ana", "Beto", "Caro"))
    assert first["status"] == "preparing" and second["status"] == "queued"
    after = client.post(f"/api/orders/{first['id']}/deliver").json()["state"]
    assert after["active"]["id"] == second["id"]
    assert [o["id"] for o in after["queue"]] == [third["id"]]
    assert after["counts"] == {"queued": 1, "preparing": 1, "served": 1, "cancelled": 0}


def test_repeated_deliver_is_harmless(client):
    first = create(client)
    create(client)
    client.post(f"/api/orders/{first['id']}/deliver")
    before = state(client)
    assert client.post(f"/api/orders/{first['id']}/deliver").status_code == 200
    assert state(client) == before


def test_invalid_transitions_are_rejected(client):
    active = create(client)
    waiting = create(client)
    assert client.post(f"/api/orders/{waiting['id']}/deliver").status_code == 409
    client.post(f"/api/orders/{waiting['id']}/cancel")
    assert client.post(f"/api/orders/{waiting['id']}/deliver").status_code == 409
    assert client.put(f"/api/orders/{waiting['id']}/items/lechero/prepared", json={"prepared": 1}).status_code == 409
    assert client.post("/api/orders/999/deliver").status_code == 404
    assert state(client)["active"]["id"] == active["id"]


def test_cancelled_orders_are_never_counted_as_served(client):
    order = create(client, items=(("moradita", 3),))
    client.post(f"/api/orders/{order['id']}/deliver")
    assert state(client)["served_by_cocktail"]["moradita"] == 3
    client.post(f"/api/orders/{order['id']}/cancel")
    after = state(client)
    assert after["served_by_cocktail"]["moradita"] == 0
    assert after["served_drinks"] == 0 and after["counts"]["served"] == 0


def test_reopen_returns_to_queue_without_taking_over_active(client):
    first = create(client, name="Ana")
    second = create(client, name="Beto")
    third = create(client, name="Caro")
    client.post(f"/api/orders/{first['id']}/deliver")
    after = client.post(f"/api/orders/{first['id']}/reopen").json()["state"]
    assert after["active"]["id"] == second["id"]
    assert [o["id"] for o in after["queue"]] == [first["id"], third["id"]]


def test_pending_summary_and_correction(client):
    order = create(client, items=(("lechero", 3), ("rapidin", 1)))
    client.put(f"/api/orders/{order['id']}/items/lechero/prepared", json={"prepared": 2})
    assert state(client)["pending_by_cocktail"]["lechero"] == 1
    version = state(client)["active"]["version"]
    edit = {"version": version, "guest_name": "Ana María", "items": [{"cocktail_id": "lechero", "quantity": 1}]}
    after = client.patch(f"/api/orders/{order['id']}", json=edit).json()["state"]
    assert after["active"]["items"] == [{"cocktail_id": "lechero", "quantity": 1, "prepared": 1}]
    assert after["pending_by_cocktail"]["rapidin"] == 0
    assert client.patch(f"/api/orders/{order['id']}", json=edit).status_code == 409  # versión antigua


def test_invalid_orders_are_not_persisted(client):
    for body in (
        order_body(name="   "),
        order_body(items=()),
        order_body(items=(("inexistente", 1),)),
        order_body(items=(("lechero", 0),)),
        order_body(items=(("lechero", 11),)),
        order_body(items=(("lechero", 1), ("lechero", 1))),
        order_body(items=(("lechero", 10), ("rapidin", 10), ("moradita", 1))),
    ):
        response = client.post("/api/orders", json=body)
        assert response.status_code == 422 and response.json()["error"]["code"]
    assert state(client)["active"] is None

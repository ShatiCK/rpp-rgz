import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


def create_test_order(client):
    response = client.post(
        "/api/v1/orders",
        headers={
            "X-Role": "buyer",
            "X-Actor": "Test Buyer",
        },
        json={
            "customer_name": "Шатравский Никита",
            "delivery_address": "Новосибирск, тестовый адрес",
            "items": [
                {"name": "Товар №1", "quantity": 2}
            ],
        },
    )

    assert response.status_code == 201
    return response.json()


def execute_action(client, order_id, action, role, data=None):
    return client.post(
        f"/api/v1/orders/{order_id}/actions/{action}",
        headers={
            "X-Role": role,
            "X-Actor": "Test Actor",
        },
        json=data or {},
    )


def test_create_order(client):
    order = create_test_order(client)

    assert order["status"] == "new"
    assert order["number"].startswith("ORD-")
    assert order["order_valid"] is None
    assert order["stock_available"] is None

    response = client.get(
        f"/api/v1/orders/{order['id']}/history"
    )

    assert response.status_code == 200

    history = response.json()

    assert len(history) == 1
    assert history[0]["action"] == "create"
    assert history[0]["from_status"] is None
    assert history[0]["to_status"] == "new"


def test_execute_action(client):
    order = create_test_order(client)

    steps = [
        ("submit", "system", {}, "on_review"),
        (
            "check_order",
            "pharmacist",
            {"order_valid": True},
            "on_review",
        ),
        (
            "check_stock",
            "warehouse",
            {"stock_available": True},
            "on_review",
        ),
        ("evaluate_checks", "system", {}, "packing"),
        ("pack", "warehouse", {}, "ready_for_delivery"),
        ("deliver", "courier", {}, "delivered"),
    ]

    for action, role, data, expected_status in steps:
        response = execute_action(
            client, order["id"], action, role, data
        )

        assert response.status_code == 200
        assert response.json()["status"] == expected_status


def test_invalid_action(client):
    order = create_test_order(client)

    response = execute_action(
        client,
        order["id"],
        "pack",
        "warehouse",
    )

    assert response.status_code == 409
    assert response.json()["error"] == "invalid_action"


def test_wrong_role(client):
    order = create_test_order(client)

    response = execute_action(
        client,
        order["id"],
        "submit",
        "buyer",
    )

    assert response.status_code == 403
    assert response.json()["error"] == "forbidden"


def test_health(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "db": "ok",
    }
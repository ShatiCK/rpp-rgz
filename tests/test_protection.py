from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app


def test_missing_order():
    with TestClient(app) as client:
        response = client.get(f"/api/v1/orders/{uuid4()}")

    assert response.status_code == 404
    assert "error" in response.json()
    assert "detail" in response.json()
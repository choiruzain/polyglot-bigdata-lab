"""Tests for the API. They need the lab's postgres container running and loaded."""
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_revenue_total():
    response = client.get("/revenue/total")
    assert response.status_code == 200
    # Every engine in the lab must give this same total.
    assert round(response.json()["total_revenue"], 2) == 19252162.85

"""Tests for the API. They need the lab's postgres container running and loaded."""
import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

TOTAL = 19252162.85  # every engine in the lab must give this same total


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_revenue_total():
    response = client.get("/revenue/total")
    assert response.status_code == 200
    assert round(response.json()["total_revenue"], 2) == TOTAL


def test_revenue_by_category():
    response = client.get("/revenue/by-category")
    assert response.status_code == 200
    rows = response.json()
    assert len(rows) == 6  # Books, Electronics, Garden, Home, Sports, Toys
    revenues = [r["revenue"] for r in rows]
    assert revenues == sorted(revenues, reverse=True)  # highest first
    assert round(sum(revenues), 2) == TOTAL  # the parts add up to the whole


def test_revenue_monthly():
    response = client.get("/revenue/monthly", params={"year": 2024})
    assert response.status_code == 200
    rows = response.json()
    assert [r["month"] for r in rows] == list(range(1, 13))
    # 2024 and 2025 together cover every order, so they add up to the total
    rows_2025 = client.get("/revenue/monthly", params={"year": 2025}).json()
    assert round(sum(r["revenue"] for r in rows + rows_2025), 2) == TOTAL


def test_revenue_monthly_invalid_year():
    assert client.get("/revenue/monthly", params={"year": 1999}).status_code == 422
    assert client.get("/revenue/monthly", params={"year": "abc"}).status_code == 422
    assert client.get("/revenue/monthly").status_code == 422  # year is required


def test_get_customer():
    response = client.get("/customers/1")
    assert response.status_code == 200
    assert response.json() == {"id": 1, "name": "Dave Adams", "city": "Lima", "signup_date": "2024-09-07"}


def test_get_customer_not_found():
    response = client.get("/customers/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Customer not found"}


# The next two tests need the mongo service running and loaded.
# CI has no MongoDB, so it skips them with: pytest -m "not mongo"
@pytest.mark.mongo
def test_get_order_from_mongo():
    response = client.get("/orders/1")
    assert response.status_code == 200
    order = response.json()
    assert order["id"] == 1
    assert order["customer_id"] == 890
    assert order["status"] == "delivered"
    assert len(order["items"]) == 5  # the order lines live inside the order document


@pytest.mark.mongo
def test_get_order_not_found():
    response = client.get("/orders/999999")
    assert response.status_code == 404
    assert response.json() == {"detail": "Order not found"}

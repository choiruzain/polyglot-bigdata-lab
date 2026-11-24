"""A tiny REST API over the lab's online-shop data in PostgreSQL (and one MongoDB endpoint)."""
import os

import psycopg
from fastapi import FastAPI, HTTPException, Query
from psycopg.rows import dict_row
from pymongo import MongoClient

# Connection settings come from environment variables.
# The defaults match docker-compose.yml (service "postgres", database "shop", user "student").
# The password has no default: it is generated into .env by scripts/init-env.sh.
DB_SETTINGS = {
    "host": os.getenv("POSTGRES_HOST", "localhost"),
    "port": int(os.getenv("POSTGRES_PORT", "5432")),
    "dbname": os.getenv("POSTGRES_DB", "shop"),
    "user": os.getenv("POSTGRES_USER", "student"),
    "password": os.getenv("POSTGRES_PASSWORD", ""),
}

# MongoDB holds the same shop data as documents: each order embeds its items.
# Defaults match docker-compose.yml (service "mongo", user "student" in database "shop").
# The password is MONGO_STUDENT_PASSWORD from .env.
mongo = MongoClient(
    host=os.getenv("MONGO_HOST", "localhost"),
    port=int(os.getenv("MONGO_PORT", "27017")),
    username=os.getenv("MONGO_USER", "student"),
    password=os.getenv("MONGO_STUDENT_PASSWORD", ""),
    authSource="shop",
    serverSelectionTimeoutMS=3000,  # fail fast if Mongo isn't running
)

# The joins every revenue question shares: order lines priced by product, delivered orders only.
DELIVERED_LINES = """
    FROM order_items oi
    JOIN products p ON p.id = oi.product_id
    JOIN orders o ON o.id = oi.order_id
    WHERE o.status = 'delivered'
"""

app = FastAPI(title="Online shop API")


def query(sql, params=None):
    """Run one SELECT and return its rows as a list of dicts.

    params are sent separately from the SQL (parameterised query),
    so user input can never change the SQL itself (no SQL injection).
    """
    # Open a short-lived connection per request: simple and fine for a teaching API.
    with psycopg.connect(**DB_SETTINGS, row_factory=dict_row) as conn:
        return conn.execute(sql, params).fetchall()


@app.get("/health")
def health():
    """Liveness check: the API process is up."""
    return {"status": "ok"}


@app.get("/revenue/total")
def revenue_total():
    """Total revenue from delivered orders."""
    rows = query("SELECT ROUND(SUM(oi.quantity * p.price), 2) AS total" + DELIVERED_LINES)
    return {"total_revenue": float(rows[0]["total"])}


@app.get("/revenue/by-category")
def revenue_by_category():
    """Delivered revenue per product category, highest first (same logic as scripts/sql/revenue.sql)."""
    rows = query(
        "SELECT p.category, ROUND(SUM(oi.quantity * p.price), 2) AS revenue"
        + DELIVERED_LINES
        + " GROUP BY p.category ORDER BY revenue DESC"
    )
    return [{"category": r["category"], "revenue": float(r["revenue"])} for r in rows]


@app.get("/revenue/monthly")
def revenue_monthly(year: int = Query(..., ge=2000, le=2100, description="Four-digit year, e.g. 2024")):
    """Delivered revenue per month for one year. FastAPI returns 422 if year is missing or out of range."""
    rows = query(
        "SELECT EXTRACT(MONTH FROM o.order_date)::int AS month,"
        " ROUND(SUM(oi.quantity * p.price), 2) AS revenue"
        + DELIVERED_LINES
        + " AND EXTRACT(YEAR FROM o.order_date) = %s"  # %s is filled in safely by psycopg
        " GROUP BY month ORDER BY month",
        (year,),
    )
    return [{"month": r["month"], "revenue": float(r["revenue"])} for r in rows]


@app.get("/customers/{customer_id}")
def get_customer(customer_id: int):
    """One customer by id, or 404 if there is no such customer."""
    rows = query(
        "SELECT id, name, city, signup_date FROM customers WHERE id = %s",
        (customer_id,),
    )
    if not rows:
        raise HTTPException(status_code=404, detail="Customer not found")
    return rows[0]  # FastAPI turns the date into an ISO string, e.g. "2024-09-07"


@app.get("/orders/{order_id}")
def get_order(order_id: int):
    """One order from MongoDB, with its items embedded in the same document (no joins needed)."""
    # find_one takes a filter document; Mongo's primary key field is "_id"
    order = mongo["shop"]["orders"].find_one({"_id": order_id})
    if order is None:
        raise HTTPException(status_code=404, detail="Order not found")
    order["id"] = order.pop("_id")  # rename to match the rest of the API
    return order

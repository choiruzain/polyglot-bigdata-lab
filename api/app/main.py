"""A tiny REST API over the lab's PostgreSQL online-shop database."""
import os

import psycopg
from fastapi import FastAPI, HTTPException, Query
from psycopg.rows import dict_row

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

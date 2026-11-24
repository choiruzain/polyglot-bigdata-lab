"""A tiny REST API over the lab's PostgreSQL online-shop database."""
import os

import psycopg
from fastapi import FastAPI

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

# The lab's revenue question: total revenue from delivered orders.
REVENUE_SQL = """
    SELECT ROUND(SUM(oi.quantity * p.price), 2)
    FROM order_items oi
    JOIN products p ON p.id = oi.product_id
    JOIN orders o ON o.id = oi.order_id
    WHERE o.status = 'delivered'
"""

app = FastAPI(title="Online shop API")


@app.get("/health")
def health():
    """Liveness check: the API process is up."""
    return {"status": "ok"}


@app.get("/revenue/total")
def revenue_total():
    """Total revenue from delivered orders, read from PostgreSQL."""
    # Open a short-lived connection per request: simple and fine for a teaching API.
    with psycopg.connect(**DB_SETTINGS) as conn:
        total = conn.execute(REVENUE_SQL).fetchone()[0]
    return {"total_revenue": float(total)}

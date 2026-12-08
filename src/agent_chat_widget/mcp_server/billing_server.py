"""Sample FastMCP stdio server backed by SQLite for order & refund actions."""

from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path

from mcp.server.fastmcp import FastMCP

DEFAULT_DB_PATH = os.environ.get(
    "AGENT_CHAT_BILLING_DB",
    str(Path.cwd() / "billing_demo.db"),
)

mcp = FastMCP("BillingActionServer")


def _get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            customer_id TEXT NOT NULL,
            item TEXT NOT NULL,
            amount REAL NOT NULL,
            status TEXT NOT NULL,
            refunded_amount REAL NOT NULL DEFAULT 0.0
        )
        """
    )
    count = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    if count == 0:
        conn.executemany(
            """
            INSERT INTO orders (order_id, customer_id, item, amount, status, refunded_amount)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            [
                ("ORD-1001", "cust_1", "Starter Plan (Monthly)", 29.99, "paid", 0.0),
                ("ORD-1002", "cust_1", "Pro Plan (Annual)", 149.00, "paid", 0.0),
                ("ORD-1003", "cust_2", "Team Add-on Pack", 89.50, "paid", 0.0),
            ],
        )
        conn.commit()
    return conn


@mcp.tool()
def get_order(order_id: str) -> str:
    """Look up a single order by its order_id (e.g. ORD-1001)."""
    with _get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM orders WHERE order_id = ?",
            (order_id.strip().upper(),),
        ).fetchone()
        if not row:
            return json.dumps({"error": f"Order {order_id} not found."})
        return json.dumps(dict(row))


@mcp.tool()
def list_orders(customer_id: str = "") -> str:
    """List orders, optionally filtered by customer_id."""
    with _get_connection() as conn:
        if customer_id.strip():
            rows = conn.execute(
                "SELECT * FROM orders WHERE customer_id = ? ORDER BY order_id",
                (customer_id.strip(),),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM orders ORDER BY order_id").fetchall()
        return json.dumps([dict(r) for r in rows])


@mcp.tool()
def process_refund(order_id: str, amount: float, reason: str = "Customer request") -> str:
    """Process a refund for an order in the billing database."""
    oid = order_id.strip().upper()
    if amount <= 0:
        return json.dumps({"error": "Refund amount must be positive."})

    with _get_connection() as conn:
        row = conn.execute("SELECT * FROM orders WHERE order_id = ?", (oid,)).fetchone()
        if not row:
            return json.dumps({"error": f"Order {oid} not found."})

        remaining = float(row["amount"]) - float(row["refunded_amount"])
        if amount > remaining + 1e-6:
            return json.dumps(
                {
                    "error": f"Requested refund ${amount:.2f} exceeds remaining refundable amount ${remaining:.2f}."
                }
            )

        new_refunded = float(row["refunded_amount"]) + float(amount)
        new_status = "refunded" if new_refunded >= float(row["amount"]) - 1e-6 else "partially_refunded"
        conn.execute(
            "UPDATE orders SET refunded_amount = ?, status = ? WHERE order_id = ?",
            (new_refunded, new_status, oid),
        )
        conn.commit()
        return json.dumps(
            {
                "ok": True,
                "order_id": oid,
                "refunded_now": amount,
                "total_refunded": new_refunded,
                "status": new_status,
                "reason": reason,
            }
        )


if __name__ == "__main__":
    mcp.run(transport="stdio")

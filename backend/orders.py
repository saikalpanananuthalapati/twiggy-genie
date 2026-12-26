
import sqlite3
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from backend.auth import get_current_user

router = APIRouter()

DB_PATH = Path(__file__).resolve().parent / "twiggy.db"


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_order_tables():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS order_confirmations (
            confirmation_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            total_price REAL NOT NULL,
            expires_at TEXT NOT NULL,
            used INTEGER DEFAULT 0
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            order_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL,
            total_price REAL NOT NULL,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            order_id TEXT NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL
        )
    """)

    conn.commit()
    conn.close()


init_order_tables()


class PlaceOrderRequest(BaseModel):
    confirmation_id: str


@router.post("/api/orders/preview")
def preview_order(user=Depends(get_current_user)):
    conn = get_db()

    cart = conn.execute(
        "SELECT dish_id, quantity FROM cart_items WHERE user_id = ?",
        (user["id"],)
    ).fetchall()

    if not cart:
        conn.close()
        raise HTTPException(status_code=400, detail="Cart is empty")

    from backend.cart import dishes

    total = 0
    items = []

    for row in cart:
        dish = next(
            (d for d in dishes if d["id"] == row["dish_id"]),
            None
        )

        if dish:
            subtotal = dish["price"] * row["quantity"]
            total += subtotal
            items.append({
                "dish_id": dish["id"],
                "dish_name": dish["name"],
                "quantity": row["quantity"],
                "subtotal": subtotal
            })

    if total > 2000:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Order exceeds ₹2000. Please confirm a smaller order."
        )

    confirmation_id = str(uuid.uuid4())
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)

    conn.execute("""
        INSERT INTO order_confirmations
        (confirmation_id, user_id, total_price, expires_at, used)
        VALUES (?, ?, ?, ?, 0)
    """, (
        confirmation_id,
        user["id"],
        total,
        expires_at.isoformat()
    ))

    conn.commit()
    conn.close()

    return {
        "message": "Order preview created. Confirm before placing.",
        "items": items,
        "total_price": total,
        "confirmation_id": confirmation_id,
        "expires_at": expires_at.isoformat()
    }


@router.post("/api/orders/place")
def place_order(
    data: PlaceOrderRequest,
    user=Depends(get_current_user)
):
    conn = get_db()

    confirmation = conn.execute("""
        SELECT * FROM order_confirmations
        WHERE confirmation_id = ? AND user_id = ?
    """, (data.confirmation_id, user["id"])).fetchone()

    if not confirmation:
        conn.close()
        raise HTTPException(status_code=404, detail="Invalid confirmation ID")

    if confirmation["used"]:
        conn.close()
        raise HTTPException(status_code=400, detail="Confirmation already used")

    expiry = datetime.fromisoformat(confirmation["expires_at"])

    if datetime.now(timezone.utc) > expiry:
        conn.close()
        raise HTTPException(status_code=400, detail="Confirmation expired")

    cart = conn.execute(
        "SELECT dish_id, quantity FROM cart_items WHERE user_id = ?",
        (user["id"],)
    ).fetchall()

    if not cart:
        conn.close()
        raise HTTPException(status_code=400, detail="Cart is empty")

    order_id = "ORD-" + uuid.uuid4().hex[:8].upper()

    conn.execute("""
        INSERT INTO orders
        (order_id, user_id, total_price, status, created_at)
        VALUES (?, ?, ?, ?, ?)
    """, (
        order_id,
        user["id"],
        confirmation["total_price"],
        "PLACED",
        datetime.now(timezone.utc).isoformat()
    ))

    for item in cart:
        conn.execute("""
            INSERT INTO order_items (order_id, dish_id, quantity)
            VALUES (?, ?, ?)
        """, (order_id, item["dish_id"], item["quantity"]))

    conn.execute(
        "UPDATE order_confirmations SET used = 1 WHERE confirmation_id = ?",
        (data.confirmation_id,)
    )

    conn.execute(
        "DELETE FROM cart_items WHERE user_id = ?",
        (user["id"],)
    )

    conn.commit()
    conn.close()

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "status": "PLACED"
    }


@router.get("/api/orders/{order_id}/track")
def track_order(order_id: str, user=Depends(get_current_user)):
    conn = get_db()

    order = conn.execute("""
        SELECT * FROM orders
        WHERE order_id = ? AND user_id = ?
    """, (order_id, user["id"])).fetchone()

    conn.close()

    if not order:
        raise HTTPException(status_code=404, detail="Order not found")

    return dict(order)


@router.post("/api/orders/{order_id}/cancel")
def cancel_order(order_id: str, user=Depends(get_current_user)):
    conn = get_db()

    order = conn.execute("""
        SELECT * FROM orders
        WHERE order_id = ? AND user_id = ?
    """, (order_id, user["id"])).fetchone()

    if not order:
        conn.close()
        raise HTTPException(status_code=404, detail="Order not found")

    if order["status"] not in ["PLACED", "ACCEPTED"]:
        conn.close()
        raise HTTPException(
            status_code=400,
            detail="Order cannot be cancelled at this stage"
        )

    conn.execute(
        "UPDATE orders SET status = 'CANCELLED' WHERE order_id = ?",
        (order_id,)
    )

    conn.commit()
    conn.close()

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }


@router.get("/api/orders/history")
def order_history(user=Depends(get_current_user)):
    conn = get_db()

    orders = conn.execute("""
        SELECT * FROM orders
        WHERE user_id = ?
        ORDER BY created_at DESC
    """, (user["id"],)).fetchall()

    conn.close()

    return {
        "orders": [dict(order) for order in orders]
    }


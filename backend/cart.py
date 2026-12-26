
import sqlite3
import json

from pathlib import Path
from fastapi import APIRouter, HTTPException, Depends
from pydantic import BaseModel, Field

from backend.auth import get_current_user

router = APIRouter()

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "twiggy.db"
DATA_DIR = BASE_DIR.parent / "data"

with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)


def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_cart_table():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            user_id TEXT NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            PRIMARY KEY (user_id, dish_id)
        )
    """)

    conn.commit()
    conn.close()


init_cart_table()


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: int = Field(default=1, ge=1, le=20)


@router.post("/api/cart/add")
def add_to_cart(
    data: AddToCartRequest,
    user=Depends(get_current_user)
):
    dish = next(
        (d for d in dishes if d["id"] == data.dish_id),
        None
    )

    if dish is None:
        raise HTTPException(status_code=404, detail="Dish not found")

    diet = user["diet"]
    veg_type = str(dish.get("veg_type", "")).lower()

    if diet == "veg" and veg_type != "veg":
        raise HTTPException(status_code=400, detail="Diet restriction violation")

    if diet == "jain" and (
        veg_type != "veg" or not dish.get("jain_friendly", False)
    ):
        raise HTTPException(status_code=400, detail="Jain diet restriction violation")

    if diet == "eggetarian" and veg_type not in ["veg", "egg"]:
        raise HTTPException(status_code=400, detail="Diet restriction violation")

    if set(
        str(a).lower() for a in dish.get("allergens", [])
    ).intersection(
        str(a).lower() for a in user["allergens"]
    ):
        raise HTTPException(status_code=400, detail="Allergen restriction violation")

    conn = get_db()

    conn.execute("""
        INSERT INTO cart_items (user_id, dish_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, dish_id)
        DO UPDATE SET quantity = quantity + excluded.quantity
    """, (user["id"], data.dish_id, data.quantity))

    conn.commit()
    conn.close()

    return {
        "message": "Dish added to cart",
        "dish": dish["name"],
        "quantity_added": data.quantity
    }


@router.get("/api/cart/view")
def view_cart(user=Depends(get_current_user)):
    conn = get_db()

    rows = conn.execute(
        "SELECT dish_id, quantity FROM cart_items WHERE user_id = ?",
        (user["id"],)
    ).fetchall()

    conn.close()

    items = []
    total = 0

    for row in rows:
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
                "price": dish["price"],
                "quantity": row["quantity"],
                "subtotal": subtotal
            })

    return {
        "items": items,
        "total_items": sum(item["quantity"] for item in items),
        "total_price": total
    }

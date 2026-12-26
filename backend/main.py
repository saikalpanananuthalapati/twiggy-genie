
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from pathlib import Path
import json

# ============================================================
# FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Twiggy Genie API",
    description="AI-powered food ordering backend",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============================================================
# LOAD DATASETS
# ============================================================

BASE_DIR = Path(__file__).resolve().parent

possible_paths = [
    BASE_DIR.parent / "data",
    BASE_DIR / "data"
]

DATA_DIR = next(
    (p for p in possible_paths if p.exists()),
    None
)

if DATA_DIR is None:
    raise FileNotFoundError(
        "Data folder not found. Place dataset inside twiggy-genie/data"
    )

with open(DATA_DIR / "restaurants.json", encoding="utf-8") as f:
    restaurants = json.load(f)

with open(DATA_DIR / "dishes.json", encoding="utf-8") as f:
    dishes = json.load(f)

# ============================================================
# HELPER FUNCTIONS
# ============================================================

def normalize(value):
    return str(value).strip().lower()


def is_diet_allowed(dish, diet):
    veg_type = normalize(dish.get("veg_type", ""))

    if diet == "veg":
        return veg_type == "veg"

    elif diet == "jain":
        return (
            veg_type == "veg"
            and dish.get("jain_friendly") is True
        )

    elif diet == "eggetarian":
        return veg_type in ["veg", "egg"]

    elif diet == "nonveg":
        return veg_type in ["veg", "egg", "nonveg"]

    return False


def has_allergen(dish, user_allergens):
    dish_allergens = {
        normalize(a) for a in dish.get("allergens", [])
    }

    user_allergens = {
        normalize(a) for a in user_allergens
    }

    return bool(dish_allergens.intersection(user_allergens))


# ============================================================
# HOME API
# ============================================================

@app.get("/")
def home():
    return {
        "message": "Welcome to Twiggy Genie API!",
        "status": "Running"
    }


# ============================================================
# HEALTH API
# ============================================================

@app.get("/health")
def health():
    return {
        "status": "healthy",
        "restaurants_loaded": len(restaurants),
        "dishes_loaded": len(dishes)
    }


# ============================================================
# RESTAURANTS API
# ============================================================

@app.get("/restaurants")
def get_restaurants(
    city: str = None,
    cuisine: str = None
):
    results = restaurants

    if city:
        results = [
            r for r in results
            if normalize(r.get("city", "")) == normalize(city)
        ]

    if cuisine:
        results = [
            r for r in results
            if normalize(cuisine) in normalize(r.get("cuisine", ""))
        ]

    return {
        "count": len(results),
        "restaurants": results
    }


# ============================================================
# RESTAURANT MENU API
# ============================================================

@app.get("/restaurants/{restaurant_id}/menu")
def get_menu(restaurant_id: str):

    restaurant = next(
        (r for r in restaurants if r["id"] == restaurant_id),
        None
    )

    if restaurant is None:
        raise HTTPException(
            status_code=404,
            detail="Restaurant not found"
        )

    menu = [
        d for d in dishes
        if d["restaurant_id"] == restaurant_id
    ]

    return {
        "restaurant": restaurant["name"],
        "restaurant_id": restaurant_id,
        "count": len(menu),
        "menu": menu
    }


# ============================================================
# SMART FOOD SEARCH API
# ============================================================

@app.get("/search/dishes")
def search_dishes(
    city: str = None,
    diet: str = "veg",
    max_price: int = 500,
    max_spice: int = 5,
    min_rating: float = 0,
    max_prep_minutes: int = 60,
    allergens: str = "",
    jain_friendly: bool = False,
    open_only: bool = True
):

    diet = normalize(diet)

    if diet not in ["veg", "jain", "eggetarian", "nonveg"]:
        raise HTTPException(
            status_code=400,
            detail="Invalid diet type"
        )

    user_allergens = [
        a.strip()
        for a in allergens.split(",")
        if a.strip()
    ]

    results = []

    for dish in dishes:

        restaurant = next(
            (
                r for r in restaurants
                if r["id"] == dish["restaurant_id"]
            ),
            None
        )

        if restaurant is None:
            continue

        if city and normalize(restaurant["city"]) != normalize(city):
            continue

        if open_only and not restaurant.get("is_open", False):
            continue

        if not is_diet_allowed(dish, diet):
            continue

        if jain_friendly and not dish.get("jain_friendly", False):
            continue

        if has_allergen(dish, user_allergens):
            continue

        if dish.get("price", 0) > max_price:
            continue

        if dish.get("spice_level", 0) > max_spice:
            continue

        if dish.get("rating", 0) < min_rating:
            continue

        if dish.get("prep_minutes", 0) > max_prep_minutes:
            continue

        results.append({
            "dish_id": dish["id"],
            "dish_name": dish["name"],
            "restaurant_id": restaurant["id"],
            "restaurant_name": restaurant["name"],
            "city": restaurant["city"],
            "cuisine": restaurant["cuisine"],
            "veg_type": dish["veg_type"],
            "jain_friendly": dish["jain_friendly"],
            "spice_level": dish["spice_level"],
            "allergens": dish["allergens"],
            "price": dish["price"],
            "prep_minutes": dish["prep_minutes"],
            "rating": dish["rating"]
        })

    return {
        "count": len(results),
        "filters": {
            "city": city,
            "diet": diet,
            "max_price": max_price,
            "max_spice": max_spice,
            "allergens_excluded": user_allergens
        },
        "results": results
    }


# ============================================================
# EXISTING AUTH, CART AND ORDER ROUTERS
# ============================================================

from backend.auth import router as auth_router
app.include_router(auth_router)

from backend.cart import router as cart_router
app.include_router(cart_router)

from backend.orders import router as orders_router
app.include_router(orders_router)


# ============================================================
# TWIGGY GENIE CHAT API
# ============================================================

class ChatRequest(BaseModel):
    message: str


@app.post("/chat")
def chat(request: ChatRequest):

    message = normalize(request.message)

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty"
        )

    # GREETING
    if message in ["hi", "hello", "hey", "hi there"]:
        reply = (
            "Hello! Welcome to Twiggy Genie! 😊\n"
            "You can ask me for any food, menu or price."
        )

    # COMPLETE FOOD MENU
    elif any(word in message for word in [
        "show food list",
        "all food",
        "full menu",
        "show menu",
        "food list",
        "all items"
    ]):

        unique_dishes = {}

        for dish in dishes:
            key = (
                dish.get("name"),
                dish.get("price")
            )
            unique_dishes[key] = dish

        reply = "Here is our complete food menu:\n"

        for dish in list(unique_dishes.values())[:30]:
            reply += (
                f"\n🍽️ {dish.get('name')} "
                f"- ₹{dish.get('price')}"
            )

    # FOOD SEARCH
    else:

        search_text = message

        remove_words = [
            "please", "give", "show", "me",
            "menu", "names", "name", "list",
            "i want", "i need", "items",
            "available", "what", "are", "the",
            "food", "can", "you", "find",
            "tell"
        ]

        for word in remove_words:
            search_text = search_text.replace(word, " ")

        search_text = " ".join(search_text.split())

        matching_dishes = []

        for dish in dishes:

            dish_name = normalize(dish.get("name", ""))

            if search_text and search_text in dish_name:
                matching_dishes.append(dish)

        # REMOVE DUPLICATES
        unique_dishes = {}

        for dish in matching_dishes:
            key = (
                dish.get("name"),
                dish.get("price")
            )
            unique_dishes[key] = dish

        # DISPLAY FOOD RESULTS
        if unique_dishes:

            reply = "Here are the available food items:\n"

            for dish in list(unique_dishes.values())[:15]:
                reply += (
                    f"\n🍽️ {dish.get('name')} "
                    f"- ₹{dish.get('price')}"
                )

            reply += (
                "\n\nWould you like to add any item to your cart?"
            )

        else:

            reply = (
                "Sorry! I couldn't find that food in our menu. "
                "Please try another food name or type 'show food list'."
            )

    return {
        "user_message": request.message,
        "reply": reply,
        "status": "success"
    }


import json
import httpx

from mcp.server.fastmcp import FastMCP

mcp = FastMCP(
    "Twiggy Genie",
    host="127.0.0.1",
    port=8001
)

BACKEND_URL = "http://127.0.0.1:8000"


@mcp.tool()
def test_connection() -> str:
    """Check whether Twiggy Genie MCP server is working."""
    return "Twiggy Genie MCP Server is running successfully!"


@mcp.tool()
def search_restaurants(city: str, cuisine: str = "") -> str:
    """Search restaurants by city and optional cuisine."""
    try:
        response = httpx.get(
            f"{BACKEND_URL}/restaurants",
            params={"city": city, "cuisine": cuisine},
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Restaurant search failed: {error}"


@mcp.tool()
def get_menu(restaurant_id: str) -> str:
    """Get the menu of a restaurant using its restaurant ID."""
    try:
        response = httpx.get(
            f"{BACKEND_URL}/restaurants/{restaurant_id}/menu",
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Menu retrieval failed: {error}"

@mcp.tool()
def add_to_cart(dish_id: str, quantity: int = 1, token: str = "") -> str:
    """Add a dish to the user's cart."""
    try:
        response = httpx.post(
            f"{BACKEND_URL}/api/cart/add",
            json={
                "dish_id": dish_id,
                "quantity": quantity
            },
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Add to cart failed: {error}"

@mcp.tool()
def view_cart(token: str) -> str:
    """View the current user's shopping cart."""
    try:
        response = httpx.get(
            f"{BACKEND_URL}/api/cart/view",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"View cart failed: {error}"

    
@mcp.tool()
def preview_order(token: str) -> str:
    """Preview the user's order before placing it."""
    try:
        response = httpx.post(
            f"{BACKEND_URL}/api/orders/preview",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Order preview failed: {error}"

@mcp.tool()
def place_order(confirmation_id: str, token: str) -> str:
    """Place an order using a valid preview confirmation ID."""
    try:
        response = httpx.post(
            f"{BACKEND_URL}/api/orders/place",
            json={
                "confirmation_id": confirmation_id
            },
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Order placement failed: {error}"

@mcp.tool()
def track_order(order_id: str, token: str) -> str:
    """Track the status of a user's order."""
    try:
        response = httpx.get(
            f"{BACKEND_URL}/api/orders/{order_id}/track",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Order tracking failed: {error}"

@mcp.tool()
def cancel_order(order_id: str, token: str) -> str:
    """Cancel an eligible user order."""
    try:
        response = httpx.post(
            f"{BACKEND_URL}/api/orders/{order_id}/cancel",
            headers={
                "Authorization": f"Bearer {token}"
            },
            timeout=15
        )
        response.raise_for_status()
        return json.dumps(response.json(), ensure_ascii=False)
    except httpx.HTTPError as error:
        return f"Order cancellation failed: {error}"


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
    




import asyncio
import json
import os
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Optional
from mcp.server import MCPServer
from mcp.server.mcpserver import Context
from mcp.server.transport_security import TransportSecuritySettings
BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT = float(os.getenv("MCP_BACKEND_TIMEOUT", "15.0"))
mcp = MCPServer(
    "Twiggy Genie",
    transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
)
def _extract_bearer_token(ctx: Context) -> str:
    """Extract Bearer token from the incoming Streamable HTTP request."""
    try:
        request = ctx.request_context.request
    except Exception:
        request = None

    if request is None:
        raise ValueError("Unauthorized: missing HTTP request context")

    auth_header = request.headers.get("authorization") or request.headers.get("Authorization")
    if not auth_header or not auth_header.lower().startswith("bearer "):
        raise ValueError("Unauthorized: missing or invalid Authorization Bearer token")

    token = auth_header.split(" ", 1)[1].strip()
    if not token:
        raise ValueError("Unauthorized: empty Bearer token")
    return token

def _sync_backend_request(
    method: str,
    path: str,
    token: Optional[str] = None,
    body: Optional[dict[str, Any]] = None,
    query: Optional[dict[str, Any]] = None,
) -> Any:
    url = f"{BACKEND_URL}{path}"
    if query:
        filtered = {k: v for k, v in query.items() if v is not None}
        if filtered:
            url = f"{url}?{urllib.parse.urlencode(filtered)}"

    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, headers=headers, method=method)

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw_err = exc.read().decode("utf-8", errors="replace")
        try:
            err_json = json.loads(raw_err)
            detail = err_json.get("detail", raw_err)
        except Exception:
            detail = raw_err
        raise ValueError(f"Backend error ({exc.code}): {detail}") from None
    except urllib.error.URLError as exc:
        raise ValueError(f"Backend unavailable: {exc.reason}") from None

async def _backend_request(
    method: str,
    path: str,
    token: Optional[str] = None,
    body: Optional[dict[str, Any]] = None,
    query: Optional[dict[str, Any]] = None,
) -> Any:
    return await asyncio.to_thread(_sync_backend_request, method, path, token, body, query)

@mcp.tool()
async def search_restaurants(
    ctx: Context,
    city: Optional[str] = None,
    cuisine: Optional[str] = None,
    veg_type: Optional[str] = None,
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_rating: Optional[float] = None,
    max_prep_time: Optional[int] = None,
    max_delivery_time: Optional[int] = None,
    user_lat: Optional[float] = None,
    user_lng: Optional[float] = None,
) -> list[dict[str, Any]]:
    """Discover open restaurants using optional filters and Haversine/fallback delivery ETA."""
    token = _extract_bearer_token(ctx)
    await _backend_request("GET", "/auth/me", token=token)
    return await _backend_request(
        "GET",
        "/restaurants/discover",
        token=token,
        query={
            "city": city,
            "cuisine": cuisine,
            "veg_type": veg_type,
            "min_price": min_price,
            "max_price": max_price,
            "min_rating": min_rating,
            "max_prep_time": max_prep_time,
            "max_delivery_time": max_delivery_time,
            "user_lat": user_lat,
            "user_lng": user_lng,
        },
    )

@mcp.tool()
async def get_menu(ctx: Context, restaurant_id: str) -> dict[str, Any]:
    """Retrieve restaurant information and its menu dishes."""
    token = _extract_bearer_token(ctx)
    await _backend_request("GET", "/auth/me", token=token)
    restaurant = await _backend_request("GET", f"/restaurants/{urllib.parse.quote(restaurant_id)}", token=token)
    dishes = await _backend_request("GET", f"/restaurants/{urllib.parse.quote(restaurant_id)}/menu", token=token)
    return {
        "restaurant": restaurant,
        "dishes": dishes,
    }

@mcp.tool()
async def add_to_cart(ctx: Context, dish_id: str, quantity: int = 1) -> dict[str, Any]:
    """Add a dish to the authenticated user's cart, enforcing dietary and allergen guardrails."""
    token = _extract_bearer_token(ctx)
    return await _backend_request(
        "POST",
        "/cart",
        token=token,
        body={"dish_id": dish_id, "quantity": quantity},
    )

@mcp.tool()
async def view_cart(ctx: Context) -> dict[str, Any]:
    """Retrieve the authenticated user's cart items and total price."""
    token = _extract_bearer_token(ctx)
    return await _backend_request("GET", "/cart", token=token)


@mcp.tool()
async def remove_from_cart(ctx: Context, dish_id: str) -> dict[str, Any]:
    """Remove a dish from the authenticated user's cart by dish_id."""
    token = _extract_bearer_token(ctx)
    return await _backend_request(
        "DELETE",
        f"/cart/{urllib.parse.quote(dish_id)}",
        token=token,
    )

@mcp.tool()
async def preview_order(ctx: Context) -> dict[str, Any]:
    """Generate an order preview with confirmation ID, ETA, total, and any warnings."""
    token = _extract_bearer_token(ctx)
    return await _backend_request("POST", "/orders/preview", token=token)

@mcp.tool()
async def place_order(
    ctx: Context,
    confirmation_id: str,
    confirm_high_value: bool = False,
) -> dict[str, Any]:
    """Place an order using a valid confirmation ID. Orders over ₹2,000 require confirm_high_value=True."""
    token = _extract_bearer_token(ctx)
    return await _backend_request(
        "POST",
        "/orders/place",
        token=token,
        body={
            "confirmation_id": confirmation_id,
            "confirm_high_value": confirm_high_value,
        },
    )

@mcp.tool()
async def track_order(ctx: Context, order_id: str) -> dict[str, Any]:
    """Track an existing order belonging to the authenticated user."""
    token = _extract_bearer_token(ctx)
    return await _backend_request(
        "GET",
        f"/orders/{urllib.parse.quote(order_id)}",
        token=token,
    )

@mcp.tool()
async def cancel_order(ctx: Context, order_id: str) -> dict[str, Any]:
    """Cancel an eligible order belonging to the authenticated user (before OUT_FOR_DELIVERY)."""
    token = _extract_bearer_token(ctx)
    return await _backend_request(
        "POST",
        f"/orders/{urllib.parse.quote(order_id)}/cancel",
        token=token,
    )

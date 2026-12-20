"""Best-effort Swiggy MCP client.

Mess Gap tries real Swiggy Food MCP data first (restaurant search + menu
items). If the MCP server is unreachable, unauthenticated, or the call
fails for any reason, every function falls back to the mock data in
data.py — the demo must never break because of a network or auth issue.

Swiggy's MCP servers speak the Model Context Protocol over HTTP, documented at:
https://mcp.swiggy.com/builders/docs/start/developer/

This client is intentionally minimal: it does NOT place real orders. Only
read-only / discovery-style tools are called. Checkout is always simulated
in this app (see routers/cart.py).
"""

import os
import httpx

import swiggy_token_store

SWIGGY_BASE = "https://mcp.swiggy.com"
SWIGGY_FOOD_MCP_URL = os.environ.get("SWIGGY_FOOD_MCP_URL", f"{SWIGGY_BASE}/food")
MCP_TIMEOUT_SECONDS = 4.0

# Token resolution order: an env-set token (e.g. on Render, pasted manually)
# wins first; otherwise fall back to the locally saved file from
# swiggy_oauth_login.py, which can be auto-refreshed. Kept in a mutable dict
# so a refresh can update the in-memory copy without a module reload.
_state = {
    "access_token": os.environ.get("SWIGGY_MCP_TOKEN"),
    "refresh_token": None,
    "client_id": None,
    "from_env": bool(os.environ.get("SWIGGY_MCP_TOKEN")),
}
if not _state["access_token"]:
    saved = swiggy_token_store.load()
    if saved:
        _state.update(saved)


class SwiggyMCPUnavailable(Exception):
    pass


# MCP requires an `initialize` handshake (protocol version + client/capabilities)
# before any `tools/call` is accepted. Without it the server rejects tool
# calls outright, which this client previously mistook for "unavailable" and
# silently fell back to mock data on every request, even with a valid token.
_initialized = False


async def _ensure_initialized(client: httpx.AsyncClient) -> None:
    global _initialized
    if _initialized:
        return
    resp = await client.post(
        SWIGGY_FOOD_MCP_URL,
        json={
            "jsonrpc": "2.0",
            "id": 0,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "mess-gap", "version": "1.0.0"},
            },
        },
        headers=_mcp_headers(),
    )
    resp.raise_for_status()
    session_id = resp.headers.get("Mcp-Session-Id")
    if session_id:
        _state["session_id"] = session_id
    _initialized = True


def _mcp_headers() -> dict:
    # Streamable-HTTP MCP transport requires Accept to list BOTH media types,
    # or the server returns 406 Not Acceptable (the bug this client used to
    # hit on every single call, before any auth/tool logic even ran).
    headers = {
        "Authorization": f"Bearer {_state['access_token']}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }
    if _state.get("session_id"):
        headers["Mcp-Session-Id"] = _state["session_id"]
    return headers


async def _refresh_token() -> bool:
    """Tries to refresh the access token using the saved refresh_token.
    Returns True on success (token updated in-memory and on disk), False if
    refresh isn't possible or fails — callers should fall back to mock data
    in that case, per Swiggy's documented 401/-32001 handling."""
    if not _state.get("refresh_token") or not _state.get("client_id"):
        return False
    try:
        async with httpx.AsyncClient(timeout=MCP_TIMEOUT_SECONDS) as client:
            resp = await client.post(
                f"{SWIGGY_BASE}/auth/token",
                json={
                    "grant_type": "refresh_token",
                    "refresh_token": _state["refresh_token"],
                    "client_id": _state["client_id"],
                },
            )
            resp.raise_for_status()
            tokens = resp.json()
    except (httpx.HTTPError, ValueError):
        return False

    _state["access_token"] = tokens["access_token"]
    # Refresh tokens rotate on each use — always persist the new one.
    _state["refresh_token"] = tokens.get("refresh_token", _state["refresh_token"])
    if not _state["from_env"]:
        swiggy_token_store.save(
            access_token=_state["access_token"],
            refresh_token=_state["refresh_token"],
            client_id=_state["client_id"],
        )
    return True


def _is_auth_error(status_code: int, data: dict | None) -> bool:
    if status_code == 401:
        return True
    if data and isinstance(data.get("error"), dict):
        return data["error"].get("code") == -32001
    return False


async def _post_tool_call(tool_name: str, arguments: dict) -> httpx.Response:
    headers = _mcp_headers()
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    async with httpx.AsyncClient(timeout=MCP_TIMEOUT_SECONDS) as client:
        await _ensure_initialized(client)
        return await client.post(SWIGGY_FOOD_MCP_URL, json=payload, headers=headers)


async def _call_tool(tool_name: str, arguments: dict) -> dict:
    """Calls one MCP tool over JSON-RPC-ish HTTP. Swiggy's exact transport
    may differ slightly by server version — check the docs link above if
    this stops matching their current API, and adjust the request shape.

    On a 401 or JSON-RPC error -32001 (Swiggy's documented auth-failure
    signals), tries one token refresh and retries the call once before
    giving up. Raises SwiggyMCPUnavailable on any failure so callers can
    fall back to mock data."""
    if not _state["access_token"]:
        raise SwiggyMCPUnavailable("no Swiggy token configured (env var or local login)")

    try:
        resp = await _post_tool_call(tool_name, arguments)
        data = None
        try:
            data = resp.json()
        except ValueError:
            pass

        if resp.status_code >= 400 or _is_auth_error(resp.status_code, data):
            if _is_auth_error(resp.status_code, data) and await _refresh_token():
                resp = await _post_tool_call(tool_name, arguments)
                data = resp.json()
            else:
                resp.raise_for_status()

        if data is None:
            data = resp.json()
        if "error" in data:
            raise SwiggyMCPUnavailable(data["error"])
        return data.get("result", {})
    except (httpx.HTTPError, ValueError) as exc:
        raise SwiggyMCPUnavailable(str(exc)) from exc


async def search_restaurants(query: str, lat: float | None = None, lng: float | None = None) -> list[dict]:
    """Returns a list of {name, id, cuisines, rating} or raises SwiggyMCPUnavailable."""
    result = await _call_tool(
        "search_restaurants",
        {"query": query, **({"lat": lat, "lng": lng} if lat and lng else {})},
    )
    return result.get("restaurants", [])


async def get_menu(restaurant_id: str) -> list[dict]:
    """Returns menu items as {id, name, price, description} or raises SwiggyMCPUnavailable."""
    result = await _call_tool("get_menu", {"restaurant_id": restaurant_id})
    return result.get("items", [])


async def try_live_menu_for_slot(meal_type: str) -> list[dict] | None:
    """Best-effort: search for restaurants matching this meal type and pull
    a few real menu items, reshaped to this app's {id, name, restaurant,
    price, health} shape (health is estimated — Swiggy's API doesn't return
    a health score, so this app assigns one heuristically from the dish name).
    Returns None on any failure, so the caller uses mock data instead."""
    try:
        restaurants = await search_restaurants(meal_type.lower())
        if not restaurants:
            return None
        items = []
        for r in restaurants[:2]:
            menu = await get_menu(r["id"])
            for item in menu[:2]:
                items.append({
                    "id": item.get("id", f"{r['id']}-{item.get('name', '')}"),
                    "name": item.get("name", "Menu item"),
                    "restaurant": r.get("name", "Restaurant"),
                    "price": item.get("price", 0),
                    "health": _estimate_health(item.get("name", "")),
                })
        return items or None
    except SwiggyMCPUnavailable:
        return None


def _estimate_health(dish_name: str) -> int:
    """Rough keyword heuristic — Swiggy's API has no nutrition score, so this
    is a placeholder. Replace with a real nutrition API if you extend this."""
    name = dish_name.lower()
    if any(w in name for w in ["salad", "oats", "bowl", "curd", "sprout", "grilled"]):
        return 5
    if any(w in name for w in ["roti", "dal", "veg", "thali"]):
        return 4
    if any(w in name for w in ["rice", "wrap", "sandwich", "paneer"]):
        return 3
    if any(w in name for w in ["fried", "biryani", "butter", "cheese"]):
        return 2
    return 3
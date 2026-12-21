"""Best-effort Swiggy MCP client.

Mess Gap tries real Swiggy Food MCP data first (menu items via `search_menu`,
scoped to the user's saved address). If the MCP server is unreachable,
unauthenticated, or the call fails for any reason, every function falls back
to the mock data in data.py — the demo must never break because of a
network or auth issue.

Docs (confirmed against the real reference pages, not guessed):
https://mcp.swiggy.com/builders/docs/start/developer/
https://mcp.swiggy.com/builders/docs/start/authenticate/
https://mcp.swiggy.com/builders/docs/reference/food/search_menu/
https://mcp.swiggy.com/builders/docs/reference/food/get_addresses/

Real shape, per those pages:
- No `initialize` handshake is documented for this endpoint — each call is
  a single JSON-RPC `tools/call` POST to mcp.swiggy.com/food.
- There IS no `search_restaurants` / `get_menu` tool pair (those were
  guessed in an earlier version of this file and don't exist). The real
  tool is `search_menu(query, addressId | latitude+longitude, ...)`,
  which needs a location — so this client first calls `get_addresses` to
  find the user's saved address and reuses it.
- A tool result's payload is in the MCP result's `structuredContent`, shaped
  like `{success, data, message}`.

This client is intentionally minimal: it does NOT place real orders. Only
read-only / discovery-style tools are called. Checkout is always simulated
in this app (see main.py's /api/cart).
"""

import os
import time
import asyncio
import httpx

import swiggy_token_store

SWIGGY_BASE = "https://mcp.swiggy.com"
SWIGGY_FOOD_MCP_URL = os.environ.get("SWIGGY_FOOD_MCP_URL", f"{SWIGGY_BASE}/food")
MCP_TIMEOUT_SECONDS = 6.0

# Fallback location for search_menu when the Swiggy account has no saved
# address (get_addresses returns empty). Defaults to Vile Parle West / Juhu,
# Mumbai (NMIMS MPSTME area) — override with SWIGGY_DEFAULT_LAT/LNG env vars
# for a different campus/hostel.
DEFAULT_LAT = float(os.environ.get("SWIGGY_DEFAULT_LAT", "19.1003"))
DEFAULT_LNG = float(os.environ.get("SWIGGY_DEFAULT_LNG", "72.8356"))

# Token resolution order: an env-set token (e.g. on Vercel/Render, pasted
# manually) wins first; otherwise fall back to the locally saved file from
# swiggy_oauth_login.py. Kept in a mutable dict so a refresh can update the
# in-memory copy without a module reload. `address_id` is cached here too
# once resolved, so we don't call get_addresses on every single request.
_state = {
    "access_token": os.environ.get("SWIGGY_MCP_TOKEN"),
    "refresh_token": None,
    "client_id": None,
    "from_env": bool(os.environ.get("SWIGGY_MCP_TOKEN")),
    "address_id": None,
}
if not _state["access_token"]:
    saved = swiggy_token_store.load()
    if saved:
        _state.update(saved)

# In-memory cache of real Swiggy search_menu responses: {cache_key: (ts, items)}.
# Prevents hammering Swiggy (which aggressively returns HTTP 429) when users
# toggle Veg/Non-veg/Jain filters, rebuild plans, or open Swap on multiple
# meal slots. On a 429/transient error, a stale real entry is preferred over
# dropping back to mock placeholder data.
MENU_CACHE_TTL_SECONDS = 300.0
_menu_cache: dict[str, tuple[float, list[dict]]] = {}
_restaurant_cache: dict[str, tuple[float, list[dict]]] = {}
_restaurant_menu_cache: dict[str, tuple[float, list[dict]]] = {}

# The hackathon test account has zero saved Swiggy addresses, so calling
# get_addresses on every cold start wastes a rate-limit slot before falling
# back to DEFAULT_LAT/LNG anyway. Set SWIGGY_USE_SAVED_ADDRESS=true to opt in.
USE_SAVED_ADDRESS = os.environ.get("SWIGGY_USE_SAVED_ADDRESS", "false").lower() == "true"


MAX_MENU_PAGES = 6  # 6 pages x 8 categories x 10 items


class SwiggyMCPUnavailable(Exception):
    pass


def _mcp_headers() -> dict:
    # Streamable-HTTP style MCP transport over plain POST still requires
    # Accept to list both media types or some gateways answer 406, even
    # when no SSE stream is ever actually sent back.
    return {
        "Authorization": f"Bearer {_state['access_token']}",
        "Content-Type": "application/json",
        "Accept": "application/json, text/event-stream",
    }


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
    payload = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "tools/call",
        "params": {"name": tool_name, "arguments": arguments},
    }
    async with httpx.AsyncClient(timeout=MCP_TIMEOUT_SECONDS) as client:
        return await client.post(SWIGGY_FOOD_MCP_URL, json=payload, headers=_mcp_headers())


async def _call_tool(tool_name: str, arguments: dict) -> dict:
    """Calls one MCP tool over JSON-RPC. Raises SwiggyMCPUnavailable (with
    the real underlying error message) on any failure, so callers can fall
    back to mock data — and so /api/swiggy-status can show *why*, instead
    of a silent fallback hiding the real problem."""
    if not _state["access_token"]:
        raise SwiggyMCPUnavailable("no Swiggy token configured (env var or local login)")

    try:
        resp = await _post_tool_call(tool_name, arguments)
        data = None
        try:
            data = resp.json()
        except ValueError:
            pass

        if resp.status_code == 429:
            retry_after = 1.0
            try:
                retry_after = min(2.0, float(resp.headers.get("Retry-After", "1.0")))
            except ValueError:
                pass
            await asyncio.sleep(retry_after)
            resp = await _post_tool_call(tool_name, arguments)
            try:
                data = resp.json()
            except ValueError:
                data = None

        if resp.status_code >= 400 or _is_auth_error(resp.status_code, data):
            if _is_auth_error(resp.status_code, data) and await _refresh_token():
                resp = await _post_tool_call(tool_name, arguments)
                data = resp.json()
            else:
                raise SwiggyMCPUnavailable(
                    f"HTTP {resp.status_code} from {tool_name}: {resp.text[:300]}"
                )

        if data is None:
            data = resp.json()
        if "error" in data:
            raise SwiggyMCPUnavailable(f"JSON-RPC error from {tool_name}: {data['error']}")

        result = data.get("result", {})
        # MCP tool results carry the real payload in structuredContent as
        # {success, data, message}; fall back to parsing content[0].text if a
        # server omits structuredContent.
        structured = result.get("structuredContent")
        if structured is None:
            content = result.get("content") or []
            if content and isinstance(content[0], dict) and "text" in content[0]:
                import json
                structured = json.loads(content[0]["text"])
        if structured is None:
            raise SwiggyMCPUnavailable(f"no structuredContent/content in {tool_name} result: {result}")
        if structured.get("success") is False:
            err = structured.get("error")
            detail = (err.get("message") if isinstance(err, dict) else err) or structured.get("message") or structured
            raise SwiggyMCPUnavailable(f"{tool_name} returned success=false: {detail}")
        # Swiggy's search_menu returns the payload directly in structuredContent
        # ({items, total, ...}) with NO {success, data} wrapper. Only unwrap
        # `data` when that wrapper is actually present, otherwise the real
        # items were discarded and every lookup silently fell back to mock.
        if "data" in structured:
            return structured.get("data") or {}
        return structured
    except (httpx.HTTPError, ValueError) as exc:
        raise SwiggyMCPUnavailable(f"{tool_name}: {exc}") from exc


async def call_tool_raw(tool_name: str, arguments: dict) -> dict:
    """Debug-only: returns the FULL {success, data, message} envelope
    (unlike _call_tool, which returns only `data`) so callers can see
    Swiggy's `message` field too, e.g. from /api/swiggy-status."""
    if not _state["access_token"]:
        raise SwiggyMCPUnavailable("no Swiggy token configured (env var or local login)")
    resp = await _post_tool_call(tool_name, arguments)
    data = resp.json()
    if resp.status_code >= 400 or "error" in data:
        raise SwiggyMCPUnavailable(f"HTTP {resp.status_code} / {data.get('error')}")
    result = data.get("result", {})
    structured = result.get("structuredContent")
    if structured is None:
        content = result.get("content") or []
        if content and isinstance(content[0], dict) and "text" in content[0]:
            import json
            structured = json.loads(content[0]["text"])
    return structured or {}


async def get_addresses() -> list[dict]:
    """Returns the authenticated user's saved Swiggy addresses."""
    data = await _call_tool("get_addresses", {})
    # Response shape per docs isn't pinned down further than {success,data};
    # handle both a bare list and a {"addresses": [...]} wrapper.
    if isinstance(data, list):
        return data
    return data.get("addresses", [])


async def _resolve_address_id(force: bool = False) -> str | None:
    if not USE_SAVED_ADDRESS and not force:
        return None
    # Cache the outcome even when it's "no address found" — without this,
    # an account with zero saved addresses called get_addresses on every
    # single request (every plan generated, every meal slot), which is
    # exactly what burned through Swiggy's rate limit (429s) during
    # testing. One lookup per server instance lifetime is enough; we fall
    # back to DEFAULT_LAT/LNG regardless once we know there's no address.
    if _state.get("address_resolved") and (_state.get("address_id") or not force):
        return _state.get("address_id")
    try:
        addresses = await get_addresses()
    except SwiggyMCPUnavailable:
        addresses = []
    _state["address_resolved"] = True
    if not addresses:
        _state["address_id"] = None
        return None
    first = addresses[0]
    addr_id = first.get("id") or first.get("addressId")
    _state["address_id"] = addr_id
    return addr_id


async def search_menu(query: str, address_id: str | None = None) -> list[dict]:
    """Real Swiggy tool: searches dishes/menu items by name, scoped to a
    location. Falls back to DEFAULT_LAT/DEFAULT_LNG when no address_id is
    given (e.g. the account has no saved address) — search_menu requires
    either an addressId or lat+lng. Returns the raw list from `data` (shape
    may be `items`, `dishes`, or a bare list depending on server version —
    this function normalizes to a list but does NOT reshape individual
    items; callers handle that defensively since the exact field names
    aren't documented beyond the {success,data,message} envelope)."""
    args = {"query": query}
    if address_id:
        args["addressId"] = address_id
    else:
        args["latitude"] = DEFAULT_LAT
        args["longitude"] = DEFAULT_LNG
    data = await _call_tool("search_menu", args)
    if isinstance(data, list):
        return data
    for key in ("items", "dishes", "results", "menuItems"):
        if key in data:
            return data[key]
    return []


async def _native_search_restaurants(query: str = "", limit: int = 20) -> list[dict] | None:
    """Real Swiggy Food MCP tool: `search_restaurants`.
    Searches nearby restaurants by keyword/cuisine/name (or broad candidate
    pool when `query` is empty). Cached in memory to avoid 429s."""
    global last_error
    clean_query = (query or "").strip()
    cache_key = clean_query.lower() or "__all_restaurants__"
    cached = _restaurant_cache.get(cache_key)
    now = time.monotonic()
    if cached and (now - cached[0]) < MENU_CACHE_TTL_SECONDS:
        last_error = None
        return cached[1][:limit]

    try:
        address_id = await _resolve_address_id()
        args: dict = {}
        if clean_query:
            args["query"] = clean_query
        if address_id:
            args["addressId"] = address_id
        else:
            args["latitude"] = DEFAULT_LAT
            args["longitude"] = DEFAULT_LNG

        data = await _call_tool("search_restaurants", args)
        raw_list = (
            data if isinstance(data, list)
            else _first(data, "restaurants", "results", "items", default=[])
        )
        if not isinstance(raw_list, list):
            raw_list = []

        normalized = [_normalize_restaurant(r) for r in raw_list if isinstance(r, dict)]
        # Prefer OPEN restaurants first when availabilityStatus is present
        normalized.sort(key=lambda r: (0 if r.get("is_open", True) else 1, -(r.get("rating") or 0)))
        if normalized:
            _restaurant_cache[cache_key] = (now, normalized)
            last_error = None
            return normalized[:limit]
        last_error = f"no restaurants returned for '{clean_query}'" if clean_query else "no restaurants returned"
        return cached[1][:limit] if cached else None
    except SwiggyMCPUnavailable as exc:
        last_error = str(exc)
        if cached:
            return cached[1][:limit]
        return None


def _normalize_restaurant(r: dict) -> dict:
    rest_id = _first(r, "id", "restaurantId", "restaurant_id", default="")
    name = _first(r, "name", "title", "restaurantName", "restaurant_name", default="Restaurant")
    area = _first(r, "area", "areaName", "restaurant_area", "locality")
    rating = _first(r, "rating", "avgRating", "restaurant_rating")
    try:
        rating_val = float(rating) if rating is not None else None
    except (TypeError, ValueError):
        rating_val = None
    cuisines = _first(r, "cuisines", "cuisine", default=[])
    if isinstance(cuisines, str):
        cuisines = [c.strip() for c in cuisines.split(",") if c.strip()]
    distance = _first(r, "distanceKm", "distance_km", "distance")
    delivery_time = _first(r, "deliveryTimeRange", "deliveryTime", "slaString", "delivery_time")
    status = _first(r, "availabilityStatus", "status", default="OPEN")
    is_open = str(status).upper() != "CLOSED"

    return {
        "id": str(rest_id or name),
        "name": name,
        "area": area,
        "rating": rating_val,
        "cuisines": cuisines if isinstance(cuisines, list) else [],
        "distance_km": distance,
        "delivery_time": delivery_time,
        "availability_status": status,
        "is_open": is_open,
    }


async def _native_get_restaurant_menu(
    restaurant_id: str,
    restaurant_name: str = "Restaurant",
    limit: int = 500,
) -> list[dict] | None:
    """Real Swiggy Food MCP tool: `get_restaurant_menu`.
    Fetches a restaurant's menu (categories -> items/subcategories) and
    flattens it into this app's normalized dish shape."""
    global last_error
    cache_key = str(restaurant_id)
    cached = _restaurant_menu_cache.get(cache_key)
    now = time.monotonic()
    if cached and (now - cached[0]) < MENU_CACHE_TTL_SECONDS:
        last_error = None
        return cached[1][:limit]

    try:
        address_id = await _resolve_address_id()
        args: dict = {"restaurantId": restaurant_id}
        if address_id:
            args["addressId"] = address_id
        else:
            args["latitude"] = DEFAULT_LAT
            args["longitude"] = DEFAULT_LNG

        # Swiggy paginates by CATEGORY (default 5/page, max 8) and caps each
        # category at 10 items, so fetch every page, not just the first.
        args["pageSize"] = 8
        try:
            data = await _call_tool("get_restaurant_menu", {**args, "page": 1})
        except SwiggyMCPUnavailable as exc:
            # get_restaurant_menu insists on a saved addressId (lat/long is
            # rejected despite the docs). Look one up and retry.
            if "addressId" not in str(exc) or "addressId" in args:
                raise
            forced = await _resolve_address_id(force=True)
            if not forced:
                raise SwiggyMCPUnavailable(
                    "Swiggy needs a saved delivery address on this account for full menus. "
                    "Add one in the Swiggy app, then mint a new token."
                ) from exc
            args.pop("latitude", None)
            args.pop("longitude", None)
            args["addressId"] = forced
            data = await _call_tool("get_restaurant_menu", {**args, "page": 1})
        rest_info = data.get("restaurant") if isinstance(data, dict) else None
        if isinstance(rest_info, dict) and rest_info.get("name"):
            restaurant_name = rest_info["name"]
        items = _flatten_restaurant_menu(data, restaurant_name)
        total_cats = data.get("totalCategories") if isinstance(data, dict) else None
        pages = 1
        if isinstance(total_cats, int) and total_cats > 8:
            pages = min(-(-total_cats // 8), MAX_MENU_PAGES)
        elif isinstance(data, dict) and data.get("hasMore"):
            pages = 2
        if pages > 1:
            more = await asyncio.gather(
                *(_call_tool("get_restaurant_menu", {**args, "page": n}) for n in range(2, pages + 1)),
                return_exceptions=True,
            )
            for page_data in more:
                if isinstance(page_data, dict):
                    items.extend(_flatten_restaurant_menu(page_data, restaurant_name))
        seen_ids = set()
        items = [i for i in items if not (i["id"] in seen_ids or seen_ids.add(i["id"]))]
        if items:
            _restaurant_menu_cache[cache_key] = (now, items)
            last_error = None
            return items[:limit]
        last_error = f"no menu items returned for restaurant '{restaurant_id}'"
        return cached[1][:limit] if cached else None
    except SwiggyMCPUnavailable as exc:
        last_error = str(exc)
        if cached:
            return cached[1][:limit]
        return None


def _flatten_restaurant_menu(data: dict, restaurant_name: str) -> list[dict]:
    if not isinstance(data, dict):
        return []
    rest_name = _first(data, "restaurantName", "restaurant_name", "name", default=restaurant_name)
    out: list[dict] = []
    categories = data.get("categories")
    if isinstance(categories, list):
        for cat in categories:
            if not isinstance(cat, dict):
                continue
            cat_name = _first(cat, "name", "title", "categoryName", default="Menu")
            cat_items = cat.get("items") or []
            for item in cat_items:
                if isinstance(item, dict):
                    norm = _normalize_live_item({**item, "restaurant_name": item.get("restaurant_name") or rest_name})
                    norm["category"] = cat_name
                    if "inStock" in item:
                        norm["in_stock"] = bool(item["inStock"])
                    out.append(norm)
            for sub in cat.get("subcategories") or []:
                if not isinstance(sub, dict):
                    continue
                sub_name = _first(sub, "name", "title", default=cat_name)
                for item in sub.get("items") or []:
                    if isinstance(item, dict):
                        norm = _normalize_live_item({**item, "restaurant_name": item.get("restaurant_name") or rest_name})
                        norm["category"] = sub_name
                        if "inStock" in item:
                            norm["in_stock"] = bool(item["inStock"])
                        out.append(norm)
    elif isinstance(data.get("items"), list):
        for item in data["items"]:
            if isinstance(item, dict):
                out.append(_normalize_live_item({**item, "restaurant_name": item.get("restaurant_name") or rest_name}))
    return out


def _first(d: dict, *keys, default=None):
    for k in keys:
        if k in d and d[k] not in (None, ""):
            return d[k]
    return default


# search_menu's `query` is a dish name (a required, non-empty field), not a
# meal category — "lunch" or "dinner" literally returns nothing. Confirmed
# against the real API: "biryani" reliably returns hundreds of real items
# near a Mumbai location, so it leads the list. Kept SHORT (not ~20 terms)
# because each term is a sequential network round-trip and a serverless
# function has a hard execution time limit — a long sequential search was
# the actual cause of silent fallback-to-mock in production, not an auth
# or location problem.
_MEAL_QUERY_TERMS = ["biryani", "thali", "rice", "roti", "paneer"]

# Per-meal search terms so Breakfast/Snacks/Lunch/Dinner don't all get the
# same dishes. Searched in PARALLEL and merged (one round-trip of latency).
_MEAL_TERMS_BY_SLOT = {
    "Breakfast": ["poha", "idli", "upma", "paratha"],
    "Lunch": ["thali", "dal rice", "rajma chawal", "paneer"],
    "Snacks": ["sandwich", "sprouts", "frankie", "samosa"],
    "Dinner": ["thali", "khichdi", "roti sabzi", "pulao"],
}

# Set whenever a live lookup fails, so callers (e.g. /api/swiggy-status or
# /api/recommend) can report *why* it fell back to mock instead of just
# silently doing so — this was the actual blind spot before.
last_error: str | None = None


async def try_live_menu_for_slot(
    meal_type: str,
    query: str | None = None,
    limit: int = 40,
) -> list[dict] | None:
    """Best-effort: searches real menu items (for `query` if provided, else
    the short `_MEAL_QUERY_TERMS` pool), caches results in-memory to avoid
    HTTP 429 rate-limits, and reshapes them to this app's
    {id, name, restaurant, price, health, is_veg, jain_likely, ...} shape.
    If Swiggy temporarily 429s/fails, returns stale cached real items if
    available before ever falling back to mock data."""
    global last_error
    clean_query = (query or "").strip()
    cache_key = clean_query.lower() if clean_query else f"__pool__{meal_type}"
    cached = _menu_cache.get(cache_key)
    now = time.monotonic()
    if cached and (now - cached[0]) < MENU_CACHE_TTL_SECONDS:
        last_error = None
        return cached[1][:limit]

    try:
        address_id = await _resolve_address_id()
        raw_items = []
        if clean_query:
            raw_items = await search_menu(clean_query, address_id)
            if not raw_items:
                last_error = f"no live results for query '{clean_query}'"
                return cached[1][:limit] if cached else None
        else:
            terms = _MEAL_TERMS_BY_SLOT.get(meal_type, _MEAL_QUERY_TERMS)
            results = await asyncio.gather(
                *(search_menu(t, address_id) for t in terms), return_exceptions=True
            )
            seen = set()
            for res in results:
                if isinstance(res, Exception):
                    last_error = str(res)
                    continue
                for it in res:
                    key = it.get("menu_item_id") or it.get("id") or it.get("name")
                    if key not in seen:
                        seen.add(key)
                        raw_items.append(it)
            if not raw_items:
                last_error = f"no results for any of {terms}"
                return cached[1][:limit] if cached else None

        items = [_normalize_live_item(item) for item in raw_items if isinstance(item, dict)]
        if items:
            _menu_cache[cache_key] = (now, items)
            last_error = None
            return items[:limit]
        return cached[1][:limit] if cached else None
    except SwiggyMCPUnavailable as exc:
        last_error = str(exc)
        if cached:
            return cached[1][:limit]
        return None


def _normalize_live_item(item: dict) -> dict:
    name = _first(item, "name", "dishName", "itemName", default="Menu item")
    price = _first(item, "price", "finalPrice", "itemPrice", default=0)
    try:
        price = round(float(price))
    except (TypeError, ValueError):
        price = 0
    restaurant = _first(
        item, "restaurant_name", "restaurant", "restaurantName", "outletName", default="Restaurant"
    )
    item_id = _first(
        item, "menu_item_id", "id", "itemId", "dishId", default=f"{restaurant}-{name}"
    )
    is_veg_raw = item.get("isVeg")
    if isinstance(is_veg_raw, bool):
        is_veg = is_veg_raw
    else:
        is_veg = _estimate_is_veg(name)

    normalized = {
        "id": str(item_id),
        "name": name,
        "restaurant": restaurant,
        "price": price,
        "health": _estimate_health(name),
        "is_veg": is_veg,
        "jain_likely": _estimate_jain(name, is_veg),
    }
    area = _first(item, "restaurant_area", "area")
    if area is not None:
        normalized["restaurant_area"] = area
    rating = _first(item, "rating", "restaurant_rating")
    if rating is not None:
        normalized["rating"] = rating
    distance_km = _first(item, "distanceKm", "distance_km")
    if distance_km is not None:
        normalized["distance_km"] = distance_km
    delivery_time = _first(item, "deliveryTimeRange", "delivery_time")
    if delivery_time is not None:
        normalized["delivery_time"] = delivery_time
    return normalized


_NON_VEG_WORDS = (
    "chicken", "mutton", "lamb", "fish", "prawn", "shrimp", "crab",
    "egg", "keema", "meat", "beef", "pork", "bacon", "sausage", "non-veg", "non veg",
)

_NON_JAIN_WORDS = _NON_VEG_WORDS + (
    "onion", "pyaaz", "pyaz", "kanda", "garlic", "lasoon", "lahsun", "lehsun",
    "potato", "aloo", "alu", "ginger", "adrak", "carrot", "gajar",
    "radish", "mooli", "beet", "mushroom", "turmeric root",
)


def _estimate_is_veg(dish_name: str) -> bool:
    """Fallback only when Swiggy omits `isVeg`."""
    name = (dish_name or "").lower()
    return not any(w in name for w in _NON_VEG_WORDS)


def _estimate_jain(dish_name: str, is_veg: bool) -> bool:
    """Heuristic only — Swiggy's API has no native Jain flag.
    Requires `is_veg` to be True and excludes dish names mentioning common
    non-Jain root vegetables/alliums or non-veg ingredients. Do NOT treat
    as guaranteed-accurate; restaurants must confirm Jain preparation."""
    if not is_veg:
        return False
    name = (dish_name or "").lower()
    if "jain" in name:
        return True
    return not any(w in name for w in _NON_JAIN_WORDS)


def _estimate_health(dish_name: str) -> int:
    """Rough keyword heuristic — Swiggy's API has no nutrition score, so this
    is a placeholder. Replace with a real nutrition API if you extend this."""
    name = (dish_name or "").lower()
    if any(w in name for w in ["salad", "oats", "bowl", "curd", "sprout", "grilled"]):
        return 5
    if any(w in name for w in ["roti", "dal", "veg", "thali"]):
        return 4
    if any(w in name for w in ["rice", "wrap", "sandwich", "paneer"]):
        return 3
    if any(w in name for w in ["fried", "biryani", "butter", "cheese"]):
        return 2
    return 3

# ---------------------------------------------------------------------------
# Restaurants derived from search_menu.
# The dedicated search_restaurants / get_restaurant_menu tools may be missing
# or return an unknown shape. search_menu is known to work and every item
# carries restaurant_id / name / area / rating / delivery time / distance, so
# restaurants (and their menus) are built from it as a reliable fallback.
# ---------------------------------------------------------------------------
_DISCOVER_TERMS = ["thali", "biryani", "rice", "paneer", "dosa", "sandwich"]
_derived_menus: dict[str, list[dict]] = {}
_DISCOVER_CUISINES = ["north indian", "south indian", "biryani", "thali", "chinese", "healthy"]


async def _derive_restaurants(query: str, limit: int) -> list[dict]:
    global last_error
    address_id = await _resolve_address_id()
    terms = [query] if query else _DISCOVER_TERMS
    results = await asyncio.gather(
        *(search_menu(t, address_id) for t in terms), return_exceptions=True
    )
    rests: dict[str, dict] = {}
    for res in results:
        if isinstance(res, Exception):
            last_error = str(res)
            continue
        for raw in res:
            if not isinstance(raw, dict):
                continue
            rid = str(raw.get("restaurant_id") or raw.get("restaurant_name") or "")
            if not rid:
                continue
            norm = _normalize_live_item(raw)
            if rid not in rests:
                try:
                    rating = float(raw.get("restaurant_rating"))
                except (TypeError, ValueError):
                    rating = None
                rests[rid] = {
                    "id": rid,
                    "name": raw.get("restaurant_name") or "Restaurant",
                    "area": raw.get("restaurant_area"),
                    "rating": rating,
                    "cuisines": [],
                    "distance_km": raw.get("distanceKm"),
                    "delivery_time": raw.get("deliveryTimeRange"),
                    "availability_status": "OPEN",
                    "is_open": True,
                }
            menu = _derived_menus.setdefault(rid, [])
            if all(m["id"] != norm["id"] for m in menu):
                menu.append(norm)
    out = sorted(rests.values(), key=lambda r: (-(r["rating"] or 0), r["distance_km"] or 99))
    return out[:limit]


async def search_restaurants(query: str = "", limit: int = 20) -> list[dict] | None:
    global last_error
    if (query or "").strip():
        live = await _native_search_restaurants(query, limit)
    else:
        # Swiggy rejects an empty query, so browse with several cuisines.
        merged: dict[str, dict] = {}
        for res in await asyncio.gather(
            *(_native_search_restaurants(t, limit) for t in _DISCOVER_CUISINES)
        ):
            for r in res or []:
                merged.setdefault(r["id"], r)
        live = sorted(merged.values(), key=lambda r: -(r.get("rating") or 0))[:limit] or None
    if live:
        return live
    native_err = last_error
    try:
        derived = await _derive_restaurants((query or "").strip(), limit)
    except SwiggyMCPUnavailable as exc:
        last_error = f"{native_err}; {exc}"
        return None
    if derived:
        last_error = None
        return derived
    last_error = native_err or "no restaurants found"
    return None


async def get_restaurant_menu(
    restaurant_id: str, restaurant_name: str = "Restaurant", limit: int = 500
) -> list[dict] | None:
    global last_error
    live = await _native_get_restaurant_menu(restaurant_id, restaurant_name, limit)
    if live:
        return live
    native_err = last_error
    items = _derived_menus.get(str(restaurant_id))
    if not items:
        # Cold start / different instance: rebuild by searching the name.
        try:
            raw = await search_menu(restaurant_name, await _resolve_address_id())
        except SwiggyMCPUnavailable as exc:
            last_error = f"{native_err}; {exc}"
            return None
        items = [
            _normalize_live_item(r)
            for r in raw
            if isinstance(r, dict) and str(r.get("restaurant_id")) == str(restaurant_id)
        ]
    if items:
        last_error = None
        return items[:limit]
    last_error = native_err or f"no menu items for '{restaurant_name}'"
    return None
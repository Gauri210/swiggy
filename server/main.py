"""Mess Gap API — FastAPI backend for the Food for Thought 2.0 prototype.

Serves both the API and the built React frontend (single deployable).

Endpoints:
  GET  /api/search      — restaurants/menu items for a meal type (Swiggy MCP, mock fallback)
  POST /api/recommend   — build a weekly plan within budget (the planner)
  POST /api/cart        — simulate adding to cart / checkout (never a real order)
  POST /api/chat        — Groq chat assistant
  GET  /*               — the React app (frontend/dist), with SPA fallback

Run locally (production-style, one server):
    npm run build && cd server && uvicorn main:app --port 8000

Dev with hot reload: see README.md.
Deploy: see DEPLOY.md at the repo root.
"""

import os
import uuid
from pathlib import Path

from dotenv import load_dotenv

# Load backend/.env before the modules below read os.environ at import time.
load_dotenv(Path(__file__).parent / ".env")

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from data import MOCK_MENU, MEALS, DAYS, PICKUP_POINTS, DELIVERY_FEE_ALONE, DELIVERY_FEE_BATCHED, CARTS, SURVEY_STATS, RESTAURANTS
from planner import build_plan, filter_by_diet, VALID_DIETS, VALID_MODES
from swiggy_mcp import (
    try_live_menu_for_slot,
    search_menu,
    search_restaurants,
    get_restaurant_menu,
    get_addresses,
    SwiggyMCPUnavailable,
    call_tool_raw,
    DEFAULT_LAT,
    DEFAULT_LNG,
    _MEAL_QUERY_TERMS,
)
import swiggy_mcp
from chat import chat_reply, ChatUnavailable

app = FastAPI(title="Mess Gap API", version="1.0.0")

# In production the frontend is served from this same origin, so CORS isn't
# needed. It's only enabled for the Vite dev server (when running the two
# separately without the dev proxy). Override with CORS_ORIGINS=a,b,c.
_dev_origins = ["http://localhost:5173", "http://127.0.0.1:5173"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in os.environ.get("CORS_ORIGINS", "").split(",") if o.strip()] or _dev_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health():
    return {"name": "Mess Gap API", "status": "ok"}


@app.get("/api/swiggy-status")
async def swiggy_status():
    """Diagnostic: confirms whether live Swiggy MCP data is actually
    reachable right now, and surfaces the real error instead of the
    silent mock fallback /api/search uses."""
    token_set = bool(os.environ.get("SWIGGY_MCP_TOKEN"))
    if not token_set:
        return {"token_set": False, "live": False, "detail": "SWIGGY_MCP_TOKEN not set in this environment"}
    addresses = []
    address_id = None
    if swiggy_mcp.USE_SAVED_ADDRESS:
        try:
            addresses = await get_addresses()
        except SwiggyMCPUnavailable as exc:
            return {"token_set": True, "live": False, "step": "get_addresses", "detail": str(exc)}
        address_id = (addresses[0].get("id") or addresses[0].get("addressId")) if addresses else None
    try:
        # Try the SAME short term pool the real app uses (not one hardcoded
        # term), and report every attempt's envelope so we can see exactly
        # which terms Swiggy finds something for, if any.
        attempts = []
        for term in _MEAL_QUERY_TERMS:
            args = {"query": term}
            if address_id:
                args["addressId"] = address_id
            else:
                args["latitude"] = DEFAULT_LAT
                args["longitude"] = DEFAULT_LNG
            envelope = await call_tool_raw("search_menu", args)
            attempts.append({"query": term, "envelope": envelope})
            if envelope.get("items") or envelope.get("data"):
                break
        return {
            "token_set": True,
            "live": True,
            "address_count": len(addresses),
            "attempts": attempts,
        }
    except SwiggyMCPUnavailable as exc:
        return {"token_set": True, "live": False, "step": "search_menu", "address_count": len(addresses), "detail": str(exc)}


@app.get("/api/meta")
def meta():
    """Static reference data the frontend needs once on load."""
    return {
        "days": DAYS,
        "meals": MEALS,
        "pickup_points": PICKUP_POINTS,
        "delivery_fee_alone": DELIVERY_FEE_ALONE,
        "delivery_fee_batched": DELIVERY_FEE_BATCHED,
        "survey_stats": SURVEY_STATS,
    }


@app.get("/api/search")
async def search(meal: str, q: str = "", diet: str = "all"):
    """Returns menu options for one meal type (Breakfast/Lunch/Snacks/Dinner).
    Tries Swiggy MCP first (searching `q` directly when provided); falls back
    to mock data only if live Swiggy data fails, flagging `source` and
    `live_data_detail`."""
    if meal not in MEALS:
        raise HTTPException(400, f"meal must be one of {MEALS}")
    clean_diet = (diet or "all").lower()
    if clean_diet not in VALID_DIETS:
        raise HTTPException(400, f"diet must be one of {list(VALID_DIETS)}")
    clean_q = (q or "").strip()

    try:
        live = await try_live_menu_for_slot(meal, query=clean_q or None)
        if live:
            filtered = filter_by_diet(live, clean_diet)
            return {
                "meal": meal,
                "query": clean_q,
                "diet": clean_diet,
                "items": filtered,
                "source": "swiggy_mcp",
            }
    except SwiggyMCPUnavailable:
        pass

    fallback = MOCK_MENU[meal]
    if clean_q:
        ql = clean_q.lower()
        fallback = [
            item for item in fallback
            if ql in item["name"].lower() or ql in item["restaurant"].lower()
        ]
    fallback = filter_by_diet(fallback, clean_diet)
    return {
        "meal": meal,
        "query": clean_q,
        "diet": clean_diet,
        "items": fallback,
        "source": "mock",
        "live_data_detail": swiggy_mcp.last_error,
    }


@app.get("/api/restaurants")
async def list_restaurants(q: str = ""):
    """Real Swiggy Food MCP `search_restaurants` discovery endpoint, with
    sample fallback when Swiggy is unreachable or rate-limited."""
    clean_q = (q or "").strip()
    live = await search_restaurants(query=clean_q)
    if live:
        return {"query": clean_q, "restaurants": live, "source": "swiggy_mcp"}

    fallback = []
    ql = clean_q.lower()
    for name, info in RESTAURANTS.items():
        cuisine_str = info.get("cuisine", "")
        if ql and ql not in name.lower() and ql not in cuisine_str.lower():
            continue
        fallback.append({
            "id": name,
            "name": name,
            "area": "Campus area (sample)",
            "rating": None,
            "cuisines": [c.strip() for c in cuisine_str.split("/") if c.strip()],
            "distance_km": None,
            "delivery_time": None,
            "availability_status": "OPEN",
            "is_open": True,
        })
    return {
        "query": clean_q,
        "restaurants": fallback,
        "source": "mock",
        "live_data_detail": swiggy_mcp.last_error,
    }


@app.get("/api/restaurants/{restaurant_id}/menu")
async def restaurant_menu(restaurant_id: str, diet: str = "all", name: str = ""):
    """Real Swiggy Food MCP `get_restaurant_menu` endpoint, flattened and
    filtered by diet (all | veg | non_veg | jain)."""
    clean_diet = (diet or "all").lower()
    if clean_diet not in VALID_DIETS:
        raise HTTPException(400, f"diet must be one of {list(VALID_DIETS)}")

    live = await get_restaurant_menu(restaurant_id, restaurant_name=name or restaurant_id)
    if live:
        return {
            "restaurant_id": restaurant_id,
            "diet": clean_diet,
            "items": filter_by_diet(live, clean_diet),
            "source": "swiggy_mcp",
        }

    # Sample fallback matching the restaurant name/id
    target = (name or restaurant_id).lower()
    fallback = [
        item
        for meal_items in MOCK_MENU.values()
        for item in meal_items
        if item["restaurant"].lower() == target
    ]
    return {
        "restaurant_id": restaurant_id,
        "diet": clean_diet,
        "items": filter_by_diet(fallback, clean_diet),
        "source": "mock",
        "live_data_detail": swiggy_mcp.last_error,
    }


class RecommendRequest(BaseModel):
    weekly_budget: float
    skipped_slots: list[dict]  # [{"day": "Mon", "meal": "Dinner"}, ...]
    use_live_data: bool = True
    diet: str = "all"
    mode: str = "healthiest"
    pinned_slots: list[dict] = []  # [{"day": "Mon", "meal": "Dinner", "item": {...}}, ...]


@app.post("/api/recommend")
async def recommend(req: RecommendRequest):
    """Builds the weekly plan: healthiest/balanced/cheapest option per skipped
    slot with variety and optional pinned meals, downgraded as needed to fit
    the budget."""
    if not req.skipped_slots:
        raise HTTPException(400, "skipped_slots must be non-empty")
    for s in req.skipped_slots:
        if s.get("meal") not in MEALS or s.get("day") not in DAYS:
            raise HTTPException(400, f"invalid slot: {s}")
    clean_diet = (req.diet or "all").lower()
    if clean_diet not in VALID_DIETS:
        raise HTTPException(400, f"diet must be one of {list(VALID_DIETS)}")
    clean_mode = (req.mode or "healthiest").lower()
    if clean_mode not in VALID_MODES:
        raise HTTPException(400, f"mode must be one of {list(VALID_MODES)}")

    menu_by_meal = None
    source = "mock"
    if req.use_live_data:
        menu_by_meal = {}
        # All meal slots share the same short _MEAL_QUERY_TERMS pool, so fetch
        # once per /api/recommend call to avoid 4x redundant Swiggy round-trips
        # (prevents 429 rate-limits and serverless timeouts).
        unique_meals = list({s["meal"] for s in req.skipped_slots})
        try:
            shared_live = await try_live_menu_for_slot(unique_meals[0])
        except SwiggyMCPUnavailable:
            shared_live = None
        if shared_live:
            for meal in unique_meals:
                menu_by_meal[meal] = shared_live
            source = "swiggy_mcp"

    plan = build_plan(
        req.skipped_slots,
        req.weekly_budget,
        menu_by_meal,
        diet=clean_diet,
        mode=clean_mode,
        pinned_slots=req.pinned_slots,
    )
    plan["source"] = source
    if source == "mock" and req.use_live_data:
        # Surfaces WHY it fell back instead of staying a silent mystery.
        plan["live_data_detail"] = swiggy_mcp.last_error
    return plan


class CartRequest(BaseModel):
    slots: list[dict]       # the plan's slots, as returned by /api/recommend
    pickup_point_id: str


@app.post("/api/cart")
def cart(req: CartRequest):
    """Simulates checkout: computes totals and batched-delivery savings,
    stores the cart in memory, and returns a confirmation. Never calls a
    real Swiggy checkout endpoint — this app only ever simulates ordering."""
    pickup = next((p for p in PICKUP_POINTS if p["id"] == req.pickup_point_id), None)
    if not pickup:
        raise HTTPException(400, "unknown pickup_point_id")
    if not req.slots:
        raise HTTPException(400, "slots must be non-empty")

    n = len(req.slots)
    food_total = sum(s["item"]["price"] for s in req.slots)
    delivery_alone = n * DELIVERY_FEE_ALONE
    delivery_batched = n * DELIVERY_FEE_BATCHED
    savings = delivery_alone - delivery_batched

    cart_id = str(uuid.uuid4())
    CARTS[cart_id] = {
        "slots": req.slots,
        "pickup_point": pickup,
        "food_total": food_total,
        "delivery_batched": delivery_batched,
        "savings": savings,
        "confirmed": True,
    }
    return {
        "cart_id": cart_id,
        "meals": n,
        "food_total": food_total,
        "delivery_alone": delivery_alone,
        "delivery_batched": delivery_batched,
        "savings": savings,
        "pickup_point": pickup,
        "simulated": True,
        "message": "Order confirmed (simulated). Nothing was sent to any restaurant.",
    }


class ChatRequest(BaseModel):
    messages: list[dict]  # [{"role": "user"|"assistant", "content": str}, ...]
    plan_context: dict | None = None


@app.post("/api/chat")
async def chat(req: ChatRequest):
    """Chat assistant backed by Groq, grounded via tool-calling into the same
    search/plan/pickup logic the UI uses. Returns a friendly fallback message
    (200, not 500) if GROQ_API_KEY isn't configured or Groq errors out, so a
    missing key never breaks the rest of the demo."""
    if not req.messages:
        raise HTTPException(400, "messages must be non-empty")
    try:
        result = await chat_reply(req.messages, plan_context=req.plan_context)
        return {**result, "available": True}
    except ChatUnavailable as exc:
        return {
            "reply": "The chat assistant isn't configured on this server (missing GROQ_API_KEY). "
                      "You can still use the Setup, Plan, Checkout and Summary screens directly.",
            "used_tools": [],
            "available": False,
            "detail": str(exc),
        }


# ---------------------------------------------------------------------------
# Frontend (built React app). Must be registered LAST so it never shadows /api.
# ---------------------------------------------------------------------------
FRONTEND_DIST = Path(__file__).resolve().parent.parent / "dist"

if FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            raise HTTPException(404, "Not found")
        candidate = (FRONTEND_DIST / full_path).resolve()
        # Serve real files at the root of dist (favicon, icons.svg, ...) but
        # never anything outside it; everything else is the SPA shell.
        if full_path and candidate.is_file() and FRONTEND_DIST in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
else:
    @app.get("/", include_in_schema=False)
    def root():
        return {
            "name": "Mess Gap API",
            "status": "ok",
            "frontend": "not built — run `npm run build`",
        }
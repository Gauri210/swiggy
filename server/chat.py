"""Groq-powered chat assistant for Mess Gap.

The LLM never invents menu items or prices itself — it calls the same
functions the UI uses (search, recommend, cart) via Groq's tool-calling,
so a chatbot answer is always backed by the real planner/mock-or-live
data. If GROQ_API_KEY is missing or the call fails, /api/chat returns a
friendly fallback message instead of crashing the whole app.
"""

import json
import os

from groq import Groq, GroqError

from data import MEALS, DAYS, PICKUP_POINTS, DELIVERY_FEE_ALONE, DELIVERY_FEE_BATCHED, MOCK_MENU, RESTAURANTS, BMI_GUIDANCE
from planner import build_plan
from swiggy_mcp import try_live_menu_for_slot, search_menu, SwiggyMCPUnavailable

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Kept short on purpose — fewer prompt tokens per request on a free/limited
# Groq key. Rules stay as compact bullets, no filler sentences.
SYSTEM_PROMPT = """Mess Gap assistant (Food for Thought 2.0 hostel meal planner). Help with: \
healthy picks, group orders/bill-splitting, pickup-point savings, general food recs, restaurant \
info, cuisine search, nutrition facts, budget-fit recs, BMI-based recs.

Rules:
- Use tools for all menu/price/nutrition/restaurant facts. Never invent a dish, price, or number.
- Tool results have a "source" field ("swiggy_mcp" or "mock"). If it's "mock", you may mention
  once that prices are sample data — don't repeat this every message.
- Nutrition (calories/protein) is only available for sample dishes, not real Swiggy items. If
  asked about a real Swiggy dish's nutrition, say Swiggy doesn't expose that, don't guess a number.
- Reply in 1-3 short sentences. No fluff, no repeating the question.
- Ask for exactly one missing input (budget, meal, people count, or BMI) only if a tool needs it.
- Checkout is always simulated — never claim a real order was placed.
"""

TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "search_meal_options",
            "description": "Get menu options (name, restaurant, price, health score 1-5) for one meal type.",
            "parameters": {
                "type": "object",
                "properties": {
                    "meal": {"type": "string", "enum": MEALS, "description": "Which meal slot"},
                },
                "required": ["meal"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "build_weekly_plan",
            "description": "Build a budget-fitting weekly plan across one or more skipped meal slots.",
            "parameters": {
                "type": "object",
                "properties": {
                    "weekly_budget": {"type": "number", "description": "Student's weekly food budget in rupees"},
                    "skipped_slots": {
                        "type": "array",
                        "items": {
                            "type": "object",
                            "properties": {
                                "day": {"type": "string", "enum": DAYS},
                                "meal": {"type": "string", "enum": MEALS},
                            },
                            "required": ["day", "meal"],
                        },
                        "description": "Which day+meal combos the student is skipping at the mess",
                    },
                },
                "required": ["weekly_budget", "skipped_slots"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "pickup_savings",
            "description": "Compute delivery savings from using a batched hostel pickup point (group order) instead of individual delivery, for a given number of meals.",
            "parameters": {
                "type": "object",
                "properties": {
                    "meal_count": {"type": "integer", "description": "Number of meals/orders being delivered"},
                },
                "required": ["meal_count"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "restaurant_info",
            "description": "Get info about a restaurant: cuisine/note for a known sample restaurant, or a live rating/area/delivery-time lookup by searching its name on Swiggy.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Restaurant name, e.g. 'Fresh Bowl' or 'Punjab Depot'"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "filter_by_cuisine",
            "description": "Find dishes of a given cuisine or dish name (e.g. Indian, biryani, pizza). Tries real Swiggy search first, falls back to sample menu data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cuisine": {"type": "string", "description": "Cuisine or dish term to search, e.g. 'Indian' or 'biryani'"},
                    "meal": {"type": "string", "enum": MEALS, "description": "Optional: restrict to one meal slot (sample data only)"},
                },
                "required": ["cuisine"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "nutrition_lookup",
            "description": "Get calories and protein for a specific SAMPLE dish by its item id (from a sample-menu search/plan result). Does not work for real Swiggy items — Swiggy doesn't expose nutrition data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "item_id": {"type": "string", "description": "Dish id, e.g. 'd2'"},
                },
                "required": ["item_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "group_order",
            "description": "Split a shared order's bill across a group, after batched-pickup delivery savings. Use when students are ordering together / splitting a bill / coordinating a group order.",
            "parameters": {
                "type": "object",
                "properties": {
                    "food_total": {"type": "number", "description": "Total food cost for the whole group order, in rupees"},
                    "people_count": {"type": "integer", "description": "Number of people splitting the order"},
                },
                "required": ["food_total", "people_count"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "bmi_recommendation",
            "description": "Given height, weight and a meal slot, compute BMI category and suggest the best-fit dish for that slot and budget.",
            "parameters": {
                "type": "object",
                "properties": {
                    "height_cm": {"type": "number"},
                    "weight_kg": {"type": "number"},
                    "meal": {"type": "string", "enum": MEALS},
                    "max_price": {"type": "number", "description": "Optional budget ceiling for this meal in rupees"},
                },
                "required": ["height_cm", "weight_kg", "meal"],
            },
        },
    },
]


async def _run_tool(name: str, args: dict) -> dict:
    if name == "search_meal_options":
        meal = args["meal"]
        try:
            live = await try_live_menu_for_slot(meal)
            if live:
                return {"meal": meal, "items": live, "source": "swiggy_mcp"}
        except SwiggyMCPUnavailable:
            pass
        return {"meal": meal, "items": MOCK_MENU[meal], "source": "mock"}

    if name == "build_weekly_plan":
        result = build_plan(args["skipped_slots"], args["weekly_budget"])
        return result

    if name == "pickup_savings":
        n = args["meal_count"]
        alone = n * DELIVERY_FEE_ALONE
        batched = n * DELIVERY_FEE_BATCHED
        return {
            "meal_count": n,
            "delivery_alone": alone,
            "delivery_batched": batched,
            "savings": alone - batched,
            "pickup_points": PICKUP_POINTS,
        }

    if name == "restaurant_info":
        # Sample data first (has a real cuisine/note we authored) — if it's
        # not one of our 9 sample restaurants, try a live Swiggy search by
        # name instead of just saying "unknown".
        info = RESTAURANTS.get(args["name"])
        if info:
            return {**info, "source": "mock"}
        try:
            results = await search_menu(args["name"])
        except SwiggyMCPUnavailable:
            results = []
        if results:
            matches = [r for r in results if isinstance(r, dict) and r.get("restaurant_name") == args["name"]]
            pool = matches or results[:1]
            sample = pool[0]
            return {
                "name": sample.get("restaurant_name", args["name"]),
                "area": sample.get("restaurant_area"),
                "rating": sample.get("restaurant_rating"),
                "rating_count": sample.get("restaurant_rating_count"),
                "delivery_time": sample.get("deliveryTimeRange"),
                "source": "swiggy_mcp",
            }
        return {"error": "restaurant not found in sample data or live search"}

    if name == "filter_by_cuisine":
        cuisine = args["cuisine"]
        try:
            live_results = await search_menu(cuisine)
        except SwiggyMCPUnavailable:
            live_results = []
        if live_results:
            items = [{
                "name": r.get("name"), "restaurant": r.get("restaurant_name"),
                "price": r.get("price"), "rating": r.get("rating"),
            } for r in live_results[:8] if isinstance(r, dict)]
            return {"cuisine": cuisine, "items": items, "source": "swiggy_mcp"}

        cuisine_l = cuisine.lower()
        meals = [args["meal"]] if args.get("meal") else MEALS
        hits = []
        for meal in meals:
            for item in MOCK_MENU[meal]:
                if cuisine_l in item["cuisine"].lower():
                    hits.append({**item, "meal": meal})
        return {"cuisine": cuisine, "items": hits, "source": "mock"}

    if name == "nutrition_lookup":
        for meal_items in MOCK_MENU.values():
            for item in meal_items:
                if item["id"] == args["item_id"]:
                    return {"name": item["name"], "calories": item["calories"],
                            "protein_g": item["protein_g"], "health": item["health"], "source": "mock"}
        return {"error": "unknown item_id — nutrition is only available for sample-menu dishes, not real Swiggy items"}

    if name == "group_order":
        n = max(1, args["people_count"])
        food_total = args["food_total"]
        delivery = DELIVERY_FEE_BATCHED  # one batched delivery for the whole group order
        per_person_food = round(food_total / n, 2)
        per_person_delivery = round(delivery / n, 2)
        per_person_total = round(per_person_food + per_person_delivery, 2)
        alone_per_person = round(food_total / n + DELIVERY_FEE_ALONE, 2)
        return {
            "people_count": n,
            "food_total": food_total,
            "delivery_batched": delivery,
            "per_person_food": per_person_food,
            "per_person_delivery": per_person_delivery,
            "per_person_total": per_person_total,
            "per_person_if_ordered_alone": alone_per_person,
            "per_person_savings": round(alone_per_person - per_person_total, 2),
            "pickup_points": PICKUP_POINTS,
        }

    if name == "bmi_recommendation":
        h_m = args["height_cm"] / 100
        bmi = round(args["weight_kg"] / (h_m * h_m), 1)
        category = (
            "underweight" if bmi < 18.5 else
            "normal" if bmi < 25 else
            "overweight" if bmi < 30 else
            "obese"
        )
        guidance = BMI_GUIDANCE[category]
        options = MOCK_MENU[args["meal"]]
        if args.get("max_price"):
            options = [o for o in options if o["price"] <= args["max_price"]] or options
        # pick highest health score within the bias direction
        best = max(options, key=lambda o: o["health"])
        return {"bmi": bmi, "category": category, "guidance": guidance["tip"],
                "suggested_item": best}

    return {"error": f"unknown tool {name}"}


class ChatUnavailable(Exception):
    pass


async def chat_reply(messages: list[dict], plan_context: dict | None = None) -> dict:
    """messages: [{"role": "user"|"assistant", "content": str}, ...] (no system
    message — added here). Returns {"reply": str, "used_tools": [str, ...]}.
    Raises ChatUnavailable if GROQ_API_KEY isn't set or the API call fails,
    so the caller can show a graceful fallback instead of a 500."""
    if not _client:
        raise ChatUnavailable("GROQ_API_KEY is not configured on this server")

    system_content = SYSTEM_PROMPT
    if plan_context:
        compact = json.dumps(plan_context, ensure_ascii=False)[:1200]
        system_content += f"\nActive student plan context: {compact}\n"

    chat_messages = [{"role": "system", "content": system_content}, *messages]
    used_tools: list[str] = []

    try:
        for _ in range(4):  # cap tool-call round-trips so a loop can't hang the request
            completion = _client.chat.completions.create(
                model=GROQ_MODEL,
                messages=chat_messages,
                tools=TOOLS,
                tool_choice="auto",
                temperature=0.3,
                max_tokens=180,
            )
            msg = completion.choices[0].message

            if not msg.tool_calls:
                return {"reply": msg.content or "", "used_tools": used_tools}

            chat_messages.append({"role": "assistant", "content": msg.content, "tool_calls": msg.tool_calls})
            for call in msg.tool_calls:
                args = json.loads(call.function.arguments or "{}")
                used_tools.append(call.function.name)
                result = await _run_tool(call.function.name, args)
                chat_messages.append({
                    "role": "tool",
                    "tool_call_id": call.id,
                    "content": json.dumps(result),
                })

        return {"reply": "Sorry, that took too many steps — try asking more simply.", "used_tools": used_tools}
    except GroqError as exc:
        raise ChatUnavailable(str(exc)) from exc
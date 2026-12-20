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
from swiggy_mcp import try_live_menu_for_slot, SwiggyMCPUnavailable

GROQ_API_KEY = os.environ.get("GROQ_API_KEY")
GROQ_MODEL = os.environ.get("GROQ_MODEL", "llama-3.3-70b-versatile")

_client = Groq(api_key=GROQ_API_KEY) if GROQ_API_KEY else None

# Kept short on purpose — fewer prompt tokens per request on a free/limited
# Groq key. Rules stay as compact bullets, no filler sentences.
SYSTEM_PROMPT = """Mess Gap assistant (Food for Thought 2.0 hostel meal planner). Help with: \
healthy picks, group-order/pickup-point savings, general food recs, restaurant info, cuisine \
filters, nutrition facts, budget-fit recs, BMI-based recs.

Rules:
- Use tools for all menu/price/nutrition/restaurant facts. Never invent a dish, price, or number.
- Reply in 1-3 short sentences. No fluff, no repeating the question.
- Ask for exactly one missing input (budget, meal, or BMI) only if a tool needs it.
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
            "description": "Get cuisine and a short note for a restaurant name that appears in the menu data.",
            "parameters": {
                "type": "object",
                "properties": {
                    "name": {"type": "string", "description": "Restaurant name, e.g. 'Fresh Bowl'"},
                },
                "required": ["name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "filter_by_cuisine",
            "description": "List menu items of a given cuisine (e.g. Indian, Continental), optionally for one meal slot.",
            "parameters": {
                "type": "object",
                "properties": {
                    "cuisine": {"type": "string", "description": "Cuisine to filter by, e.g. 'Indian'"},
                    "meal": {"type": "string", "enum": MEALS, "description": "Optional: restrict to one meal slot"},
                },
                "required": ["cuisine"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "nutrition_lookup",
            "description": "Get calories and protein for a specific dish by its item id (from a prior search/plan result).",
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
        info = RESTAURANTS.get(args["name"])
        return info or {"error": "unknown restaurant"}

    if name == "filter_by_cuisine":
        cuisine = args["cuisine"].lower()
        meals = [args["meal"]] if args.get("meal") else MEALS
        hits = []
        for meal in meals:
            for item in MOCK_MENU[meal]:
                if cuisine in item["cuisine"].lower():
                    hits.append({**item, "meal": meal})
        return {"cuisine": args["cuisine"], "items": hits}

    if name == "nutrition_lookup":
        for meal_items in MOCK_MENU.values():
            for item in meal_items:
                if item["id"] == args["item_id"]:
                    return {"name": item["name"], "calories": item["calories"],
                            "protein_g": item["protein_g"], "health": item["health"]}
        return {"error": "unknown item_id"}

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


async def chat_reply(messages: list[dict]) -> dict:
    """messages: [{"role": "user"|"assistant", "content": str}, ...] (no system
    message — added here). Returns {"reply": str, "used_tools": [str, ...]}.
    Raises ChatUnavailable if GROQ_API_KEY isn't set or the API call fails,
    so the caller can show a graceful fallback instead of a 500."""
    if not _client:
        raise ChatUnavailable("GROQ_API_KEY is not configured on this server")

    chat_messages = [{"role": "system", "content": SYSTEM_PROMPT}, *messages]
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

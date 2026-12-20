"""The planner: pick the healthiest menu item per skipped slot, then
downgrade whichever slot loses the least health per rupee saved, until
the plan fits the weekly budget. Same logic as the original prototype,
ported to Python so it's testable and so the frontend doesn't need to
re-implement it."""

from data import MOCK_MENU, MEALS


VALID_DIETS = ("all", "veg", "non_veg", "jain")


def filter_by_diet(options: list[dict], diet: str | None) -> list[dict]:
    """Filters normalized menu options by diet: all | veg | non_veg | jain."""
    d = (diet or "all").lower()
    if d == "veg":
        return [o for o in options if o.get("is_veg") is True]
    if d == "non_veg":
        return [o for o in options if o.get("is_veg") is False]
    if d == "jain":
        return [o for o in options if o.get("jain_likely") is True]
    return options


def best_health_choice(options: list[dict]) -> int:
    best = 0
    for i, o in enumerate(options):
        if o["health"] > options[best]["health"] or (
            o["health"] == options[best]["health"] and o["price"] < options[best]["price"]
        ):
            best = i
    return best


def build_plan(
    skipped_slots: list[dict],
    weekly_budget: float,
    menu_by_meal: dict[str, list[dict]] | None = None,
    diet: str = "all",
) -> dict:
    """skipped_slots: list of {"day": "Mon", "meal": "Dinner"}.
    menu_by_meal: optional override (e.g. from Swiggy MCP); falls back to MOCK_MENU per meal type.
    diet: optional filter ("all" | "veg" | "non_veg" | "jain").
    Returns {"slots": [...], "total": number, "avg_health": number, "fits_budget": bool, ...}."""
    menu_by_meal = menu_by_meal or {}
    clean_diet = (diet or "all").lower()
    if clean_diet not in VALID_DIETS:
        clean_diet = "all"

    choice: dict[int, int] = {}
    slot_menus = []
    diet_relaxed = False
    for slot in skipped_slots:
        options = menu_by_meal.get(slot["meal"]) or MOCK_MENU[slot["meal"]]
        filtered = filter_by_diet(options, clean_diet)
        if filtered:
            slot_menus.append(filtered)
        else:
            diet_relaxed = True
            slot_menus.append(options)
    for i, options in enumerate(slot_menus):
        choice[i] = best_health_choice(options)

    def total():
        return sum(slot_menus[i][choice[i]]["price"] for i in range(len(slot_menus)))

    guard = 200
    while total() > weekly_budget and guard > 0:
        guard -= 1
        best_move = None  # (slot_index, option_index, cost)
        for i, options in enumerate(slot_menus):
            cur = options[choice[i]]
            for j, o in enumerate(options):
                if o["price"] < cur["price"]:
                    cost = (cur["health"] - o["health"]) / (cur["price"] - o["price"])
                    if best_move is None or cost < best_move[2]:
                        best_move = (i, j, cost)
        if best_move is None:
            break
        choice[best_move[0]] = best_move[1]

    result_slots = []
    for i, slot in enumerate(skipped_slots):
        item = slot_menus[i][choice[i]]
        result_slots.append({**slot, "item": item})

    grand_total = total()
    avg_health = (
        sum(slot_menus[i][choice[i]]["health"] for i in range(len(slot_menus))) / len(slot_menus)
        if slot_menus else 0
    )
    cheapest_total = sum(min(o["price"] for o in options) for options in slot_menus) if slot_menus else 0

    return {
        "slots": result_slots,
        "total": grand_total,
        "avg_health": round(avg_health, 1),
        "fits_budget": grand_total <= weekly_budget,
        "cheapest_possible": cheapest_total,
        "diet": clean_diet,
        "diet_relaxed": diet_relaxed,
    }

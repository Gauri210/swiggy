"""The planner: pick the healthiest menu item per skipped slot, then
downgrade whichever slot loses the least health per rupee saved, until
the plan fits the weekly budget. Same logic as the original prototype,
ported to Python so it's testable and so the frontend doesn't need to
re-implement it."""

from data import MOCK_MENU, MEALS

VALID_DIETS = ("all", "veg", "non_veg", "jain")
VALID_MODES = ("healthiest", "balanced", "cheapest")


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


def _score_option(option: dict, mode: str, usage_count: int, is_prev: bool) -> tuple:
    """Returns a comparable tuple where larger is better."""
    health = option.get("health", 3)
    price = option.get("price", 0)
    # Variety penalty so consecutive skipped slots don't all pick the exact
    # same dish when alternatives exist.
    repeat_penalty = (2 if is_prev else 0) + usage_count
    if mode == "cheapest":
        return (-price, health, -repeat_penalty)
    if mode == "balanced":
        # Balance health, price, and strong variety
        return (-repeat_penalty, health, -price)
    # Default: "healthiest" — prioritize health, while gently breaking repeats
    # so consecutive meals aren't identical when a close alternative exists.
    effective_health = health - (1.1 if is_prev else 0.0) - (0.35 * usage_count)
    return (effective_health, health, -price)


def best_health_choice(options: list[dict]) -> int:
    best = 0
    for i, o in enumerate(options):
        if o["health"] > options[best]["health"] or (
            o["health"] == options[best]["health"] and o["price"] < options[best]["price"]
        ):
            best = i
    return best


def _best_initial_choice(
    options: list[dict],
    mode: str,
    used_counts: dict[str, int],
    prev_id: str | None,
) -> int:
    best = 0
    best_score = _score_option(
        options[0], mode, used_counts.get(str(options[0].get("id")), 0), str(options[0].get("id")) == prev_id
    )
    for i in range(1, len(options)):
        o = options[i]
        oid = str(o.get("id"))
        score = _score_option(o, mode, used_counts.get(oid, 0), oid == prev_id)
        if score > best_score:
            best = i
            best_score = score
    return best


def build_plan(
    skipped_slots: list[dict],
    weekly_budget: float,
    menu_by_meal: dict[str, list[dict]] | None = None,
    diet: str = "all",
    mode: str = "healthiest",
    pinned_slots: list[dict] | None = None,
) -> dict:
    """skipped_slots: list of {"day": "Mon", "meal": "Dinner"}.
    menu_by_meal: optional override (e.g. from Swiggy MCP); falls back to MOCK_MENU per meal type.
    diet: optional filter ("all" | "veg" | "non_veg" | "jain").
    mode: "healthiest" | "balanced" | "cheapest".
    pinned_slots: optional list of {"day": ..., "meal": ..., "item": {...}} locked by the user."""
    menu_by_meal = menu_by_meal or {}
    clean_diet = (diet or "all").lower()
    if clean_diet not in VALID_DIETS:
        clean_diet = "all"
    clean_mode = (mode or "healthiest").lower()
    if clean_mode not in VALID_MODES:
        clean_mode = "healthiest"

    pinned_map: dict[tuple[str, str], dict] = {}
    for p in pinned_slots or []:
        if p.get("day") and p.get("meal") and isinstance(p.get("item"), dict):
            pinned_map[(p["day"], p["meal"])] = p["item"]

    choice: dict[int, int] = {}
    pinned_indices: set[int] = set()
    slot_menus: list[list[dict]] = []
    diet_relaxed = False
    used_counts: dict[str, int] = {}
    prev_id: str | None = None

    for i, slot in enumerate(skipped_slots):
        key = (slot["day"], slot["meal"])
        if key in pinned_map:
            pinned_item = pinned_map[key]
            slot_menus.append([pinned_item])
            choice[i] = 0
            pinned_indices.add(i)
            pid = str(pinned_item.get("id"))
            used_counts[pid] = used_counts.get(pid, 0) + 1
            prev_id = pid
            continue

        options = menu_by_meal.get(slot["meal"]) or MOCK_MENU[slot["meal"]]
        filtered = filter_by_diet(options, clean_diet)
        if filtered:
            slot_menus.append(filtered)
        else:
            diet_relaxed = True
            slot_menus.append(options)

        pick = _best_initial_choice(slot_menus[i], clean_mode, used_counts, prev_id)
        choice[i] = pick
        oid = str(slot_menus[i][pick].get("id"))
        used_counts[oid] = used_counts.get(oid, 0) + 1
        prev_id = oid

    def total():
        return sum(slot_menus[i][choice[i]]["price"] for i in range(len(slot_menus)))

    guard = 200
    while total() > weekly_budget and guard > 0:
        guard -= 1
        best_move = None  # (slot_index, option_index, cost)
        for i, options in enumerate(slot_menus):
            if i in pinned_indices:
                continue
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
        result_slots.append({**slot, "item": item, "pinned": i in pinned_indices})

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
        "mode": clean_mode,
        "diet_relaxed": diet_relaxed,
    }

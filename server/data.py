"""In-memory mock data for Mess Gap. No database — JSON-shaped Python dicts,
good enough for a demo and a judge reading the code."""

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MEALS = ["Breakfast", "Lunch", "Snacks", "Dinner"]

# Fallback menu, used whenever Swiggy MCP is unavailable or unconfigured.
# h = health score 1-5 (higher is healthier), used by the planner.
MOCK_MENU = {
    "Breakfast": [
        {"id": "b1", "name": "Poha and chai", "restaurant": "Campus Tiffin Co.", "price": 70, "health": 3,
         "cuisine": "Indian", "calories": 320, "protein_g": 7, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Vile Parle West", "rating": 4.2, "distance_km": 0.6, "delivery_time": "15-20 mins"},
        {"id": "b2", "name": "Egg bhurji wrap", "restaurant": "Wrap Station", "price": 95, "health": 4,
         "cuisine": "Indian", "calories": 340, "protein_g": 18, "is_veg": False, "jain_likely": False,
         "restaurant_area": "Irla", "rating": 4.3, "distance_km": 0.9, "delivery_time": "20-25 mins"},
        {"id": "b3", "name": "Oats, banana and curd bowl", "restaurant": "Fresh Bowl", "price": 120, "health": 5,
         "cuisine": "Continental", "calories": 310, "protein_g": 14, "is_veg": True, "jain_likely": True,
         "restaurant_area": "Juhu", "rating": 4.5, "distance_km": 1.3, "delivery_time": "20-25 mins"},
    ],
    "Lunch": [
        {"id": "l1", "name": "Veg thali", "restaurant": "Annapurna Meals", "price": 110, "health": 4,
         "cuisine": "Indian", "calories": 520, "protein_g": 16, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Vile Parle West", "rating": 4.4, "distance_km": 0.8, "delivery_time": "25-30 mins"},
        {"id": "l2", "name": "Paneer rice bowl", "restaurant": "Bowl Co.", "price": 150, "health": 4,
         "cuisine": "Indian", "calories": 560, "protein_g": 22, "is_veg": True, "jain_likely": True,
         "restaurant_area": "JVPD Scheme", "rating": 4.3, "distance_km": 1.4, "delivery_time": "25-30 mins"},
        {"id": "l3", "name": "Chicken biryani", "restaurant": "Biryani House", "price": 180, "health": 2,
         "cuisine": "Indian", "calories": 650, "protein_g": 28, "is_veg": False, "jain_likely": False,
         "restaurant_area": "Juhu", "rating": 4.1, "distance_km": 1.8, "delivery_time": "30-35 mins"},
    ],
    "Snacks": [
        {"id": "s1", "name": "Sprout chaat", "restaurant": "Chaat Corner", "price": 60, "health": 5,
         "cuisine": "Indian", "calories": 180, "protein_g": 9, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Vile Parle West", "rating": 4.4, "distance_km": 0.5, "delivery_time": "15-20 mins"},
        {"id": "s2", "name": "Veg sandwich", "restaurant": "Wrap Station", "price": 75, "health": 3,
         "cuisine": "Continental", "calories": 260, "protein_g": 7, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Irla", "rating": 4.2, "distance_km": 0.9, "delivery_time": "15-20 mins"},
        {"id": "s3", "name": "Samosa pair", "restaurant": "Campus Tiffin Co.", "price": 40, "health": 1,
         "cuisine": "Indian", "calories": 310, "protein_g": 5, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Vile Parle West", "rating": 4.0, "distance_km": 0.6, "delivery_time": "15-20 mins"},
    ],
    "Dinner": [
        {"id": "d1", "name": "Dal rice combo", "restaurant": "Annapurna Meals", "price": 100, "health": 4,
         "cuisine": "Indian", "calories": 480, "protein_g": 17, "is_veg": True, "jain_likely": True,
         "restaurant_area": "Vile Parle West", "rating": 4.4, "distance_km": 0.8, "delivery_time": "25-30 mins"},
        {"id": "d2", "name": "Roti sabzi and curd", "restaurant": "Home Kitchen", "price": 130, "health": 5,
         "cuisine": "Indian", "calories": 440, "protein_g": 15, "is_veg": True, "jain_likely": False,
         "restaurant_area": "Gulmohar Rd", "rating": 4.6, "distance_km": 1.1, "delivery_time": "25-30 mins"},
        {"id": "d3", "name": "Butter chicken and naan", "restaurant": "Tandoor Point", "price": 210, "health": 2,
         "cuisine": "Indian", "calories": 720, "protein_g": 26, "is_veg": False, "jain_likely": False,
         "restaurant_area": "Juhu", "rating": 4.2, "distance_km": 2.0, "delivery_time": "30-35 mins"},
    ],
}

# Static info for chatbot "about this restaurant" answers — name, cuisine,
# a one-line note. Keeps restaurant Q&A grounded instead of invented.
RESTAURANTS = {
    "Campus Tiffin Co.": {"cuisine": "Indian", "note": "Home-style tiffin meals, budget-friendly"},
    "Wrap Station": {"cuisine": "Indian/Continental", "note": "Wraps and sandwiches, quick service"},
    "Fresh Bowl": {"cuisine": "Continental/Healthy", "note": "Bowls, oats and high-protein options"},
    "Annapurna Meals": {"cuisine": "Indian", "note": "Thalis and combo meals, large portions"},
    "Bowl Co.": {"cuisine": "Indian", "note": "Rice bowls, mid-range pricing"},
    "Biryani House": {"cuisine": "Indian", "note": "Biryani specialist, rich and filling"},
    "Chaat Corner": {"cuisine": "Indian", "note": "Street-food snacks, light and cheap"},
    "Home Kitchen": {"cuisine": "Indian", "note": "Home-cooked style, balanced meals"},
    "Tandoor Point": {"cuisine": "Indian", "note": "Tandoor and curries, higher calorie"},
}

PICKUP_POINTS = [
    {"id": "gate", "name": "Hostel main gate", "distance": "2 min walk", "students_this_week": 14},
    {"id": "canteen", "name": "Campus canteen counter", "distance": "5 min walk", "students_this_week": 9},
    {"id": "library", "name": "Library entrance", "distance": "4 min walk", "students_this_week": 6},
]

# Very rough BMI category -> dietary steer, for the chatbot's bmi_recommendation
# tool. Not medical advice — a simple heuristic for a hackathon prototype.
BMI_GUIDANCE = {
    "underweight": {"range": "< 18.5", "calorie_bias": "higher", "protein_bias": "higher",
                    "tip": "favor higher-calorie, higher-protein options like biryani, paneer bowls, egg wraps"},
    "normal": {"range": "18.5–24.9", "calorie_bias": "moderate", "protein_bias": "moderate",
               "tip": "balanced thalis and combo meals work well"},
    "overweight": {"range": "25–29.9", "calorie_bias": "lower", "protein_bias": "higher",
                   "tip": "favor high-health-score, lower-calorie options like dal rice, sprout chaat, oats bowl"},
    "obese": {"range": ">= 30", "calorie_bias": "lower", "protein_bias": "higher",
              "tip": "favor the lowest-calorie, highest-health-score options and smaller portions"},
}

DELIVERY_FEE_ALONE = 35
DELIVERY_FEE_BATCHED = 12

# Simple in-memory cart store: {cart_id: {...}}. Resets on server restart —
# fine for a demo; swap for Redis/Postgres if this becomes a real product.
CARTS: dict[str, dict] = {}

# A few sample survey stats for the dashboard slide / API, pulled from the
# team's real survey once it closes. Replace with real numbers before submission.
SURVEY_STATS = {
    "n": 56,
    "avg_meals_skipped_per_week": 4.2,
    "pct_run_out_of_budget": 61,
    "avg_delivery_fee_paid": 38,
    "pct_would_use_pickup_point": 72,
}

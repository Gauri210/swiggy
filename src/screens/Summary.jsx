export default function Summary({ plan, cartResult, weeklyBudget, onEdit, onRestart }) {
  const mine = cartResult.food_total + cartResult.delivery_batched;
  const pct = weeklyBudget ? Math.round((mine / weeklyBudget) * 100) : 0;
  const barPct = Math.min(100, pct);
  const monthlySavings = cartResult.savings * 4;
  const avgMealPrice = cartResult.meals ? Math.round(cartResult.food_total / cartResult.meals) : 0;
  const extraMeals = avgMealPrice > 0 ? Math.floor(monthlySavings / avgMealPrice) : 0;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="font-head font-semibold text-lg text-swiggy-dark">Week summary</h2>
      </div>

      <div className="bg-green-50 text-good font-semibold rounded-lg px-3 py-2.5 text-sm">
        {cartResult.message}
      </div>

      <div className="grid grid-cols-2 gap-2.5">
        <Stat label="Meals covered" value={cartResult.meals} />
        <Stat label="Budget used" value={`${pct}%`} />
        <Stat label="Saved on delivery" value={`₹${cartResult.savings}`} />
        <Stat label="Average health score" value={`${plan.avg_health}/5`} />
      </div>

      <div className="h-2.5 rounded-full bg-neutral-100 overflow-hidden">
        <div
          className={`h-full rounded-full ${pct > 100 ? "bg-bad" : "bg-swiggy-orange"}`}
          style={{ width: `${barPct}%` }}
        />
      </div>
      <p className="text-sm text-neutral-500">
        Food plus batched delivery: ₹{mine} of ₹{weeklyBudget} this week. Pickup:{" "}
        {cartResult.pickup_point.name}.
      </p>
      <div className="bg-green-50 border border-green-200 rounded-xl px-3 py-2 text-xs text-good font-semibold">
        At this pace, batching saves ~₹{monthlySavings.toLocaleString("en-IN")}/month
        {extraMeals > 0 ? ` — enough for ${extraMeals} extra meal${extraMeals === 1 ? "" : "s"}.` : "."}
      </div>

      <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2">
        All figures are simulated for this prototype. Replace with your real survey numbers
        before submission.
      </p>

      <div className="flex gap-3">
        <button onClick={onEdit} className="flex-1 border border-swiggy-orange text-swiggy-orange rounded-xl py-3 font-semibold">
          Edit plan
        </button>
        <button onClick={onRestart} className="flex-1 bg-swiggy-orange text-white rounded-xl py-3 font-semibold hover:bg-swiggy-orange-dark">
          Start over
        </button>
      </div>
    </div>
  );
}

function Stat({ label, value }) {
  return (
    <div className="border border-neutral-200 rounded-xl px-3 py-2.5">
      <div className="text-xs text-neutral-500">{label}</div>
      <div className="font-head font-bold text-xl font-tabular text-swiggy-dark">{value}</div>
    </div>
  );
}

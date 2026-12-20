const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

const BUDGET_PRESETS = [
  { value: 1500, label: "₹1,500 Tight" },
  { value: 2400, label: "₹2,400 Balanced" },
  { value: 3500, label: "₹3,500 Comfort" },
];

function presetSkipped(kind) {
  const s = {};
  if (kind === "weekday_dinners") {
    for (let d = 0; d < 5; d++) s[`${d}-Dinner`] = true;
  } else if (kind === "weekends") {
    for (const d of [5, 6]) {
      s[`${d}-Lunch`] = true;
      s[`${d}-Dinner`] = true;
    }
  } else if (kind === "all_lunches") {
    for (let d = 0; d < 7; d++) s[`${d}-Lunch`] = true;
  }
  return s;
}

export default function Setup({
  monthlyBudget,
  setMonthlyBudget,
  weeklyBudget,
  skipped,
  setSkipped,
  onContinue,
  loading,
  days,
  meals,
}) {
  const dayLabels = days?.length ? days : DAYS;
  const skipCount = Object.values(skipped).filter(Boolean).length;

  function toggle(dayIdx, meal) {
    const key = `${dayIdx}-${meal}`;
    setSkipped({ ...skipped, [key]: !skipped[key] });
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="font-head font-semibold text-lg text-swiggy-dark">Set up your week</h2>
        <p className="text-sm text-neutral-500 mt-0.5">
          Sample student: hostel, 3rd year. Tap the mess meals you usually skip.
        </p>
      </div>

      <div className="flex flex-col gap-1.5">
        <label htmlFor="monthly" className="text-sm font-semibold text-swiggy-dark">
          Monthly food budget outside the mess (₹)
        </label>
        <input
          id="monthly"
          type="number"
          min={300}
          step={100}
          value={monthlyBudget}
          onChange={(e) => setMonthlyBudget(Number(e.target.value) || 0)}
          className="font-tabular border border-neutral-200 rounded-lg px-3 py-2.5 focus:outline-none focus:ring-2 focus:ring-swiggy-orange"
        />
        <p className="text-xs text-neutral-500">About ₹{weeklyBudget.toLocaleString("en-IN")} a week.</p>
        <div className="flex gap-1.5 flex-wrap pt-0.5">
          {BUDGET_PRESETS.map((p) => (
            <button
              key={p.value}
              type="button"
              onClick={() => setMonthlyBudget(p.value)}
              className={`text-[11px] px-2.5 py-1 rounded-full border font-medium transition ${
                monthlyBudget === p.value
                  ? "bg-swiggy-orange-soft border-swiggy-orange text-swiggy-orange-dark font-semibold"
                  : "bg-white border-neutral-200 text-neutral-600 hover:border-swiggy-orange"
              }`}
            >
              {p.label}
            </button>
          ))}
        </div>
      </div>

      <div className="flex gap-1.5 flex-wrap items-center">
        <span className="text-[11px] text-neutral-400 mr-0.5">Quick fill:</span>
        {[
          { id: "weekday_dinners", label: "Weekday dinners" },
          { id: "weekends", label: "Weekends" },
          { id: "all_lunches", label: "All lunches" },
          { id: "clear", label: "Clear" },
        ].map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => setSkipped(presetSkipped(p.id))}
            className="text-[11px] px-2 py-0.5 rounded-md border border-neutral-200 bg-neutral-50 text-neutral-600 hover:border-swiggy-orange hover:text-swiggy-orange-dark transition"
          >
            {p.label}
          </button>
        ))}
      </div>

      <div
        className="grid gap-1.5 text-xs"
        style={{ gridTemplateColumns: "44px repeat(4, 1fr)" }}
        role="group"
        aria-label="Skipped meals"
      >
        <span />
        {meals.map((m) => (
          <span key={m} className="text-center text-[11px] text-neutral-500">
            {m}
          </span>
        ))}
        {dayLabels.map((day, d) => (
          <>
            <span key={`label-${day}`} className="self-center">
              {day}
            </span>
            {meals.map((meal) => {
              const key = `${d}-${meal}`;
              const on = !!skipped[key];
              return (
                <button
                  key={key}
                  type="button"
                  aria-pressed={on}
                  onClick={() => toggle(d, meal)}
                  className={`py-2 rounded-lg border text-[11px] font-medium transition ${
                    on
                      ? "bg-swiggy-orange-soft border-swiggy-orange text-swiggy-orange-dark"
                      : "bg-neutral-50 border-neutral-200 text-neutral-400"
                  }`}
                >
                  {on ? "Skip" : "Mess"}
                </button>
              );
            })}
          </>
        ))}
      </div>

      <p className="text-sm text-neutral-500">{skipCount} meals a week to cover outside the mess.</p>

      <button
        onClick={onContinue}
        disabled={skipCount === 0 || loading}
        className="bg-swiggy-orange text-white font-semibold rounded-xl py-3 disabled:opacity-40 hover:bg-swiggy-orange-dark transition"
      >
        {loading ? "Building your plan…" : "Explore dishes"}
      </button>
    </div>
  );
}

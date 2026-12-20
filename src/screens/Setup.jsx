const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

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

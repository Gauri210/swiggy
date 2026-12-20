import { useState } from "react";
import { api } from "../api";

export default function Plan({ plan, onBack, onContinue, onSwap, weeklyBudget }) {
  const [openIndex, setOpenIndex] = useState(null);
  const [altOptions, setAltOptions] = useState({});
  const [loadingAlts, setLoadingAlts] = useState(false);
  const overBudget = plan.cheapest_possible > weeklyBudget;

  async function openSwap(index, meal) {
    if (openIndex === index) {
      setOpenIndex(null);
      return;
    }
    setOpenIndex(index);
    if (!altOptions[meal]) {
      setLoadingAlts(true);
      try {
        const res = await api.search(meal);
        setAltOptions((prev) => ({ ...prev, [meal]: res.items }));
      } catch {
        // search is a nice-to-have here; swapping still works with nothing loaded
      } finally {
        setLoadingAlts(false);
      }
    }
  }

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="font-head font-semibold text-lg text-swiggy-dark">Your weekly plan</h2>
        <p className="text-sm text-neutral-500 mt-0.5">
          Smart plan: the healthiest meals that fit your budget. Tight budgets swap in the meal
          that costs the most health per rupee saved.
        </p>
      </div>

      {overBudget && (
        <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2">
          Even the cheapest options cost ₹{Math.round(plan.cheapest_possible)}, which is over
          your budget. Raise the budget or skip fewer meals.
        </p>
      )}

      <div className="flex flex-col gap-3">
        {plan.slots.map((slot, i) => {
          const open = openIndex === i;
          const options = altOptions[slot.meal] || [];
          return (
            <div key={`${slot.day}-${slot.meal}`} className="border border-neutral-200 rounded-xl p-3 flex flex-col gap-2">
              <div className="flex justify-between items-start gap-2">
                <div>
                  <div className="text-[11px] uppercase tracking-wide text-neutral-400">
                    {slot.day} · {slot.meal}
                  </div>
                  <div className="font-semibold text-swiggy-dark">{slot.item.name}</div>
                  <div className="text-xs text-neutral-500">{slot.item.restaurant}</div>
                </div>
                <div className="text-right shrink-0">
                  <div className="font-tabular font-semibold">₹{slot.item.price}</div>
                  <span
                    className={`inline-block text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                      slot.item.health >= 4 ? "bg-green-50 text-good" : "bg-amber-50 text-warn"
                    }`}
                  >
                    Health {slot.item.health}/5
                  </span>
                </div>
              </div>
              <button
                onClick={() => openSwap(i, slot.meal)}
                className="text-xs font-semibold text-swiggy-orange self-start"
              >
                {open ? "Hide options" : "Swap meal"}
              </button>
              {open && (
                <div className="flex flex-col gap-1.5">
                  {loadingAlts && <p className="text-xs text-neutral-400">Loading options…</p>}
                  {options.map((opt) => (
                    <button
                      key={opt.id}
                      onClick={() => onSwap(i, opt)}
                      className={`flex justify-between text-sm px-3 py-2 rounded-lg border ${
                        opt.id === slot.item.id
                          ? "border-swiggy-orange bg-swiggy-orange-soft"
                          : "border-neutral-200"
                      }`}
                    >
                      <span>
                        {opt.name} · Health {opt.health}/5
                      </span>
                      <span className="font-tabular font-semibold">₹{opt.price}</span>
                    </button>
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      <div className="flex gap-3">
        <button onClick={onBack} className="flex-1 border border-swiggy-orange text-swiggy-orange rounded-xl py-3 font-semibold">
          Back
        </button>
        <button onClick={onContinue} className="flex-1 bg-swiggy-orange text-white rounded-xl py-3 font-semibold hover:bg-swiggy-orange-dark">
          Choose pickup
        </button>
      </div>
    </div>
  );
}

import { useState } from "react";
import { api } from "../api";
import { DietBadge, DishTile, RatingPill } from "../components/DishVisuals";

const DIET_OPTIONS = [
  { id: "all", label: "All" },
  { id: "veg", label: "Veg" },
  { id: "non_veg", label: "Non-veg" },
  { id: "jain", label: "Jain" },
];

const MODE_OPTIONS = [
  { id: "healthiest", label: "Healthiest" },
  { id: "balanced", label: "Balanced" },
  { id: "cheapest", label: "Cheapest" },
];

export default function Plan({
  plan,
  diet = "all",
  onDietChange,
  mode = "healthiest",
  onModeChange,
  onTogglePin,
  onReoptimize,
  planLoading = false,
  onBack,
  onContinue,
  onSwap,
  weeklyBudget,
}) {
  const [openIndex, setOpenIndex] = useState(null);
  const [altOptions, setAltOptions] = useState({});
  const [altSource, setAltSource] = useState({});
  const [loadingAlts, setLoadingAlts] = useState(false);
  const [planQuery, setPlanQuery] = useState("");
  const [swapQuery, setSwapQuery] = useState("");
  const overBudget = plan.cheapest_possible > weeklyBudget;
  const isLive = plan.source === "swiggy_mcp";

  async function fetchAlts(meal, q = "") {
    setLoadingAlts(true);
    try {
      const res = await api.search(meal, { q, diet });
      const key = `${meal}::${diet}::${q.trim().toLowerCase()}`;
      setAltOptions((prev) => ({ ...prev, [key]: res.items || [] }));
      setAltSource((prev) => ({ ...prev, [key]: res.source }));
    } catch {
      // search is a nice-to-have here; swapping still works with nothing loaded
    } finally {
      setLoadingAlts(false);
    }
  }

  async function openSwap(index, meal) {
    if (openIndex === index) {
      setOpenIndex(null);
      return;
    }
    setOpenIndex(index);
    setSwapQuery("");
    const key = `${meal}::${diet}::`;
    if (!altOptions[key]) {
      await fetchAlts(meal, "");
    }
  }

  function handleSelectDiet(nextDiet) {
    setOpenIndex(null);
    if (onDietChange) {
      onDietChange(nextDiet);
    }
  }

  const cleanPlanQuery = planQuery.trim().toLowerCase();
  const visibleSlots = plan.slots
    .map((slot, index) => ({ slot, index }))
    .filter(({ slot }) => {
      if (!cleanPlanQuery) return true;
      return (
        slot.item.name.toLowerCase().includes(cleanPlanQuery) ||
        slot.item.restaurant.toLowerCase().includes(cleanPlanQuery) ||
        slot.day.toLowerCase().includes(cleanPlanQuery) ||
        slot.meal.toLowerCase().includes(cleanPlanQuery)
      );
    });

  const hasPinned = plan.slots.some((s) => s.pinned);

  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-head font-semibold text-lg text-swiggy-dark">Your weekly plan</h2>
          <span
            className={`text-[10px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${
              isLive ? "bg-green-50 text-good border border-green-200" : "bg-amber-50 text-warn border border-amber-200"
            }`}
          >
            {isLive ? "Live Swiggy menu" : "Sample fallback"}
          </span>
        </div>
        <p className="text-sm text-neutral-500 mt-0.5">
          Smart plan: the healthiest meals that fit your budget. Tight budgets swap in the meal
          that costs the most health per rupee saved.
        </p>
        <div className="grid grid-cols-3 gap-2 mt-2.5">
          <div className="bg-neutral-50 border border-neutral-200 rounded-lg px-2.5 py-1.5">
            <div className="text-[10px] text-neutral-500">Meals</div>
            <div className="font-head font-bold text-sm font-tabular text-swiggy-dark">
              {plan.slots.length}
            </div>
          </div>
          <div className="bg-neutral-50 border border-neutral-200 rounded-lg px-2.5 py-1.5">
            <div className="text-[10px] text-neutral-500">Avg health</div>
            <div className="font-head font-bold text-sm font-tabular text-good">
              {Number(plan.avg_health).toFixed(1)}/5
            </div>
          </div>
          <div className="bg-neutral-50 border border-neutral-200 rounded-lg px-2.5 py-1.5">
            <div className="text-[10px] text-neutral-500">Total</div>
            <div className="font-head font-bold text-sm font-tabular text-swiggy-dark">
              ₹{Math.round(plan.total)}
            </div>
          </div>
        </div>
      </div>

      {!isLive && plan.live_data_detail && (
        <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2 border border-amber-200">
          Could not load live Swiggy data ({plan.live_data_detail}). Showing sample fallback menu.
        </p>
      )}

      <div className="flex flex-col gap-2">
        <input
          type="search"
          value={planQuery}
          onChange={(e) => setPlanQuery(e.target.value)}
          placeholder="Search your plan (dish, restaurant, day, meal)…"
          className="w-full text-sm px-3 py-2 rounded-xl border border-neutral-200 focus:outline-none focus:border-swiggy-orange"
        />
        <div className="flex gap-1.5 flex-wrap">
          {DIET_OPTIONS.map((opt) => (
            <button
              key={opt.id}
              type="button"
              disabled={planLoading}
              onClick={() => handleSelectDiet(opt.id)}
              className={`text-xs px-3 py-1.5 rounded-full border font-semibold transition ${
                diet === opt.id
                  ? "bg-swiggy-orange text-white border-swiggy-orange"
                  : "bg-white text-neutral-600 border-neutral-200 hover:border-swiggy-orange"
              } ${planLoading ? "opacity-60 cursor-wait" : ""}`}
            >
              {opt.label}
            </button>
          ))}
        </div>
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <div className="flex gap-1.5 flex-wrap">
            {MODE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                disabled={planLoading}
                onClick={() => onModeChange && onModeChange(opt.id)}
                className={`text-[11px] px-2.5 py-1 rounded-full border font-medium transition ${
                  mode === opt.id
                    ? "bg-swiggy-dark text-white border-swiggy-dark"
                    : "bg-neutral-50 text-neutral-600 border-neutral-200 hover:border-swiggy-dark"
                } ${planLoading ? "opacity-60 cursor-wait" : ""}`}
              >
                {opt.label}
              </button>
            ))}
          </div>
          {hasPinned && onReoptimize && (
            <button
              type="button"
              disabled={planLoading}
              onClick={onReoptimize}
              className="text-[11px] font-semibold text-swiggy-orange hover:underline disabled:opacity-50"
            >
              Re-optimize unlocked
            </button>
          )}
        </div>
        {diet === "jain" && (
          <p className="text-[11px] bg-emerald-50 text-emerald-800 rounded-lg px-2.5 py-1.5 border border-emerald-200">
            Jain filter is a name-based heuristic (veg items excluding onion, garlic, potato &amp;
            root-veg keywords). Always verify preparation with the restaurant before ordering.
          </p>
        )}
        {plan.diet_relaxed && (
          <p className="text-[11px] bg-amber-50 text-warn rounded-lg px-2.5 py-1.5">
            No exact {diet === "jain" ? "likely Jain" : diet.replace("_", "-")} match was returned
            for one or more slots, so unfiltered options were shown for those slots.
          </p>
        )}
      </div>

      {overBudget && (
        <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2">
          Even the cheapest options cost ₹{Math.round(plan.cheapest_possible)}, which is over
          your budget. Raise the budget or skip fewer meals.
        </p>
      )}

      {planLoading ? (
        <p className="text-sm text-neutral-500 text-center py-4">Updating plan with live Swiggy menu…</p>
      ) : visibleSlots.length === 0 ? (
        <div className="border border-dashed border-neutral-200 rounded-xl p-4 text-center flex flex-col gap-2 items-center">
          <p className="text-sm text-neutral-500">No meals in your plan match “{planQuery}”.</p>
          <button
            type="button"
            onClick={() => setPlanQuery("")}
            className="text-xs font-semibold text-swiggy-orange"
          >
            Clear search
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-3">
          {visibleSlots.map(({ slot, index: i }) => {
            const open = openIndex === i;
            const cacheKey = `${slot.meal}::${diet}::${swapQuery.trim().toLowerCase()}`;
            const options = altOptions[cacheKey] || [];
            const source = altSource[cacheKey];
            return (
              <div key={`${slot.day}-${slot.meal}`} className="border border-neutral-200 rounded-xl p-3 flex flex-col gap-2">
                <div className="flex items-start gap-2.5">
                  <DishTile name={slot.item.name} />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-[11px] uppercase tracking-wide text-neutral-400">
                        {slot.day} · {slot.meal}
                      </span>
                      <DietBadge item={slot.item} />
                      <RatingPill rating={slot.item.rating} />
                    </div>
                    <div className="font-semibold text-swiggy-dark mt-0.5 leading-snug">
                      {slot.item.name}
                    </div>
                    <div className="text-[11px] text-neutral-500 mt-0.5">
                      {[
                        slot.item.restaurant,
                        slot.item.restaurant_area,
                        slot.item.distance_km ? `${slot.item.distance_km} km` : null,
                        slot.item.delivery_time,
                      ]
                        .filter(Boolean)
                        .join(" · ")}
                    </div>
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
                <div className="flex items-center justify-between gap-2">
                  <button
                    onClick={() => openSwap(i, slot.meal)}
                    className="text-xs font-semibold text-swiggy-orange"
                  >
                    {open ? "Hide options" : "Swap meal"}
                  </button>
                  {onTogglePin && (
                    <button
                      type="button"
                      onClick={() => onTogglePin(i)}
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-md border transition ${
                        slot.pinned
                          ? "bg-swiggy-orange-soft text-swiggy-orange-dark border-swiggy-orange"
                          : "text-neutral-500 border-neutral-200 hover:border-swiggy-orange"
                      }`}
                    >
                      {slot.pinned ? "Pinned" : "Pin"}
                    </button>
                  )}
                </div>
                {open && (
                  <div className="flex flex-col gap-2 pt-1 border-t border-neutral-100">
                    <form
                      onSubmit={(e) => {
                        e.preventDefault();
                        fetchAlts(slot.meal, swapQuery);
                      }}
                      className="flex gap-1.5"
                    >
                      <input
                        type="search"
                        value={swapQuery}
                        onChange={(e) => setSwapQuery(e.target.value)}
                        placeholder="Search Swiggy dishes (e.g. paneer, dosa)…"
                        className="flex-1 text-xs px-2.5 py-1.5 rounded-lg border border-neutral-200 focus:outline-none focus:border-swiggy-orange"
                      />
                      <button
                        type="submit"
                        className="text-xs font-semibold px-3 py-1.5 rounded-lg bg-swiggy-orange text-white"
                      >
                        Search
                      </button>
                    </form>
                    {loadingAlts && <p className="text-xs text-neutral-400">Loading Swiggy options…</p>}
                    {!loadingAlts && options.length === 0 && (
                      <p className="text-xs text-neutral-400">
                        No {diet === "all" ? "" : `${diet.replace("_", "-")} `}options found
                        {swapQuery.trim() ? ` for “${swapQuery.trim()}”` : ""}. Try another search term.
                      </p>
                    )}
                    {!loadingAlts && options.length > 0 && (
                      <div className="flex flex-col gap-1.5 max-h-60 overflow-y-auto pr-0.5">
                        {source && (
                          <div className="text-[10px] text-neutral-400">
                            Showing {options.length} {source === "swiggy_mcp" ? "live Swiggy" : "sample"} options
                          </div>
                        )}
                        {options.map((opt) => (
                          <button
                            key={opt.id}
                            onClick={() => onSwap(i, opt)}
                            className={`flex justify-between items-start gap-2 text-left text-sm px-3 py-2 rounded-lg border ${
                              opt.id === slot.item.id
                                ? "border-swiggy-orange bg-swiggy-orange-soft"
                                : "border-neutral-200 hover:border-swiggy-orange"
                            }`}
                          >
                            <div className="min-w-0">
                              <div className="font-medium text-xs text-swiggy-dark truncate">
                                {opt.name}
                              </div>
                              <div className="flex items-center gap-1.5 flex-wrap mt-0.5">
                                <span className="text-[11px] text-neutral-500">
                                  {opt.restaurant} · Health {opt.health}/5
                                </span>
                                <DietBadge item={opt} />
                              </div>
                            </div>
                            <span className="font-tabular font-semibold text-xs shrink-0">
                              ₹{opt.price}
                            </span>
                          </button>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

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

import { useEffect, useState } from "react";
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

const PRICE_OPTIONS = [
  { value: null, label: "Any ₹" },
  { value: 100, label: "≤ ₹100" },
  { value: 150, label: "≤ ₹150" },
  { value: 200, label: "≤ ₹200" },
];

const QUICK_CRAVINGS = ["biryani", "thali", "paneer", "rice", "roti"];

const SORT_OPTIONS = [
  { id: "recommended", label: "Recommended" },
  { id: "price_asc", label: "Price ↑" },
  { id: "health", label: "Healthiest" },
  { id: "rating", label: "Top rated" },
];

export default function Discover({
  weeklyBudget,
  skipCount,
  meals,
  diet,
  setDiet,
  mode,
  setMode,
  pinnedItems,
  onTogglePin,
  onBack,
  onBuildPlan,
  loading,
}) {
  const [browseMode, setBrowseMode] = useState("dishes"); // "dishes" | "restaurants"
  const [query, setQuery] = useState("");
  const [submittedQuery, setSubmittedQuery] = useState("");
  const [maxPrice, setMaxPrice] = useState(null);
  const [sortBy, setSortBy] = useState("recommended");
  const [results, setResults] = useState([]);
  const [restaurants, setRestaurants] = useState([]);
  const [activeRestaurant, setActiveRestaurant] = useState(null);
  const [source, setSource] = useState(null);
  const [liveError, setLiveError] = useState(null);
  const [searching, setSearching] = useState(false);

  const searchMeal = meals?.[1] || "Lunch";

  async function runSearch(q = query, activeDiet = diet) {
    setSearching(true);
    setSubmittedQuery(q.trim());
    setActiveRestaurant(null);
    try {
      const res = await api.search(searchMeal, { q, diet: activeDiet });
      setResults(res.items || []);
      setSource(res.source);
      setLiveError(res.live_data_detail || null);
    } catch {
      setResults([]);
      setSource(null);
      setLiveError("Could not reach search API.");
    } finally {
      setSearching(false);
    }
  }

  async function runRestaurantSearch(q = query) {
    setSearching(true);
    setSubmittedQuery(q.trim());
    setActiveRestaurant(null);
    try {
      const res = await api.restaurants(q);
      setRestaurants(res.restaurants || []);
      setSource(res.source);
      setLiveError(res.live_data_detail || null);
    } catch {
      setRestaurants([]);
      setSource(null);
      setLiveError("Could not reach restaurants API.");
    } finally {
      setSearching(false);
    }
  }

  async function openRestaurant(rest, activeDiet = diet) {
    setActiveRestaurant(rest);
    setSearching(true);
    try {
      const res = await api.restaurantMenu(rest.id, { diet: activeDiet, name: rest.name });
      setResults(res.items || []);
      setSource(res.source);
      setLiveError(res.live_data_detail || null);
    } catch {
      setResults([]);
      setLiveError("Could not load restaurant menu.");
    } finally {
      setSearching(false);
    }
  }

  useEffect(() => {
    if (browseMode === "dishes") {
      runSearch(submittedQuery, diet);
    } else if (activeRestaurant) {
      openRestaurant(activeRestaurant, diet);
    } else {
      runRestaurantSearch(submittedQuery);
    }
  }, [diet, browseMode]);

  const filteredResults = (maxPrice
    ? results.filter((item) => item.price <= maxPrice)
    : [...results]
  ).sort((a, b) => {
    if (sortBy === "price_asc") return (a.price || 0) - (b.price || 0);
    if (sortBy === "health") return (b.health || 0) - (a.health || 0) || (a.price || 0) - (b.price || 0);
    if (sortBy === "rating") return (Number(b.rating) || 0) - (Number(a.rating) || 0);
    return 0;
  });

  const avgBudgetPerMeal = skipCount ? Math.round(weeklyBudget / skipCount) : 0;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <div className="flex items-center justify-between gap-2">
          <h2 className="font-head font-semibold text-lg text-swiggy-dark">Explore dishes</h2>
          {source && (
            <span
              className={`text-[10px] font-semibold px-2 py-0.5 rounded-full shrink-0 ${
                source === "swiggy_mcp"
                  ? "bg-green-50 text-good border border-green-200"
                  : "bg-amber-50 text-warn border border-amber-200"
              }`}
            >
              {source === "swiggy_mcp" ? "Live Swiggy menu" : "Sample fallback"}
            </span>
          )}
        </div>
        <p className="text-sm text-neutral-500 mt-0.5">
          Search dishes, filter by diet or price, and pin favorites before we build your{" "}
          {skipCount}-meal plan (~₹{avgBudgetPerMeal}/meal).
        </p>
      </div>

      {source === "mock" && liveError && (
        <p className="text-[11px] bg-amber-50 text-warn rounded-lg px-2.5 py-1.5 border border-amber-200">
          Swiggy live search unavailable ({liveError}). Showing sample fallback menu.
        </p>
      )}

      <div className="grid grid-cols-2 gap-1.5 bg-neutral-100 p-1 rounded-xl">
        {[
          { id: "dishes", label: "Dishes" },
          { id: "restaurants", label: "Restaurants" },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            onClick={() => {
              setActiveRestaurant(null);
              setBrowseMode(tab.id);
            }}
            className={`text-xs font-semibold py-2 rounded-lg transition ${
              browseMode === tab.id
                ? "bg-white text-swiggy-dark shadow-sm"
                : "text-neutral-500 hover:text-swiggy-dark"
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      <form
        onSubmit={(e) => {
          e.preventDefault();
          if (browseMode === "restaurants") {
            runRestaurantSearch(query);
          } else {
            runSearch(query, diet);
          }
        }}
        className="flex gap-2"
      >
        <input
          type="search"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder={
            browseMode === "restaurants"
              ? "Search restaurants or cuisines…"
              : "Search dishes or restaurants…"
          }
          className="flex-1 text-sm px-3 py-2.5 rounded-xl border border-neutral-200 focus:outline-none focus:border-swiggy-orange"
        />
        <button
          type="submit"
          disabled={searching}
          className="bg-swiggy-orange text-white text-sm font-semibold px-4 rounded-xl hover:bg-swiggy-orange-dark disabled:opacity-50"
        >
          {searching ? "…" : "Go"}
        </button>
      </form>

      {activeRestaurant && (
        <div className="flex items-center justify-between gap-2 bg-swiggy-orange-soft border border-swiggy-orange rounded-xl px-3 py-2">
          <div className="min-w-0">
            <div className="text-xs font-semibold text-swiggy-dark truncate">
              Menu: {activeRestaurant.name}
            </div>
            {activeRestaurant.area && (
              <div className="text-[11px] text-neutral-600 truncate">{activeRestaurant.area}</div>
            )}
          </div>
          <button
            type="button"
            onClick={() => setActiveRestaurant(null)}
            className="text-xs font-semibold text-swiggy-orange shrink-0"
          >
            All restaurants
          </button>
        </div>
      )}

      {!activeRestaurant && (
        <div className="flex gap-1.5 flex-wrap">
          {QUICK_CRAVINGS.map((term) => (
            <button
              key={term}
              type="button"
              onClick={() => {
                setQuery(term);
                if (browseMode === "restaurants") {
                  runRestaurantSearch(term);
                } else {
                  runSearch(term, diet);
                }
              }}
              className={`text-[11px] px-2.5 py-1 rounded-full border transition ${
                submittedQuery.toLowerCase() === term
                  ? "border-swiggy-orange bg-swiggy-orange-soft text-swiggy-orange-dark font-semibold"
                  : "border-neutral-200 bg-neutral-50 text-neutral-600 hover:border-swiggy-orange"
              }`}
            >
              {term}
            </button>
          ))}
        </div>
      )}

      <div className="flex flex-col gap-2 bg-neutral-50 border border-neutral-200 rounded-xl p-3">
        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-neutral-500">
            Diet
          </span>
          <div className="flex gap-1 flex-wrap">
            {DIET_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setDiet(opt.id)}
                className={`text-xs px-2.5 py-1 rounded-full border font-semibold transition ${
                  diet === opt.id
                    ? "bg-swiggy-orange text-white border-swiggy-orange"
                    : "bg-white text-neutral-600 border-neutral-200"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-neutral-500">
            Max price
          </span>
          <div className="flex gap-1 flex-wrap">
            {PRICE_OPTIONS.map((opt) => (
              <button
                key={String(opt.value)}
                type="button"
                onClick={() => setMaxPrice(opt.value)}
                className={`text-xs px-2.5 py-1 rounded-full border font-medium transition ${
                  maxPrice === opt.value
                    ? "bg-swiggy-dark text-white border-swiggy-dark"
                    : "bg-white text-neutral-600 border-neutral-200"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="flex items-center justify-between gap-2 flex-wrap">
          <span className="text-[11px] font-semibold uppercase tracking-wide text-neutral-500">
            Plan goal
          </span>
          <div className="flex gap-1 flex-wrap">
            {MODE_OPTIONS.map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => setMode(opt.id)}
                className={`text-xs px-2.5 py-1 rounded-full border font-medium transition ${
                  mode === opt.id
                    ? "bg-swiggy-orange-soft text-swiggy-orange-dark border-swiggy-orange font-semibold"
                    : "bg-white text-neutral-600 border-neutral-200"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        {(browseMode === "dishes" || activeRestaurant) && (
          <div className="flex items-center justify-between gap-2 flex-wrap">
            <span className="text-[11px] font-semibold uppercase tracking-wide text-neutral-500">
              Sort
            </span>
            <div className="flex gap-1 flex-wrap">
              {SORT_OPTIONS.map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setSortBy(opt.id)}
                  className={`text-[11px] px-2 py-0.5 rounded-md border font-medium transition ${
                    sortBy === opt.id
                      ? "bg-swiggy-dark text-white border-swiggy-dark"
                      : "bg-white text-neutral-600 border-neutral-200"
                  }`}
                >
                  {opt.label}
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      {diet === "jain" && (
        <p className="text-[11px] bg-emerald-50 text-emerald-800 rounded-lg px-2.5 py-1.5 border border-emerald-200">
          Jain filter is a name-based heuristic (veg items excluding onion, garlic, potato &amp;
          root-veg keywords). Always verify with the restaurant.
        </p>
      )}

      {searching ? (
        <p className="text-sm text-neutral-400 text-center py-6">
          {browseMode === "restaurants" && !activeRestaurant ? "Finding restaurants…" : "Searching menu…"}
        </p>
      ) : browseMode === "restaurants" && !activeRestaurant ? (
        restaurants.length === 0 ? (
          <div className="border border-dashed border-neutral-200 rounded-xl p-5 text-center flex flex-col gap-2 items-center">
            <p className="text-sm text-neutral-500">
              No restaurants found{submittedQuery ? ` for “${submittedQuery}”` : ""}.
            </p>
            <button
              type="button"
              onClick={() => {
                setQuery("");
                runRestaurantSearch("");
              }}
              className="text-xs font-semibold text-swiggy-orange"
            >
              Show all
            </button>
          </div>
        ) : (
          <div className="flex flex-col gap-2.5 max-h-[300px] overflow-y-auto pr-0.5">
            {restaurants.map((rest) => {
              const metaParts = [
                rest.cuisines?.length ? rest.cuisines.slice(0, 2).join(", ") : null,
                rest.area,
                rest.rating ? `★ ${rest.rating}` : null,
                rest.distance_km ? `${rest.distance_km} km` : null,
                rest.delivery_time,
              ].filter(Boolean);
              return (
                <button
                  key={rest.id}
                  type="button"
                  onClick={() => openRestaurant(rest, diet)}
                  className="text-left border border-neutral-200 rounded-xl p-3 flex justify-between items-start gap-2 hover:border-swiggy-orange transition"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="font-semibold text-sm text-swiggy-dark">{rest.name}</span>
                      {rest.is_open === false && (
                        <span className="text-[10px] font-semibold px-1.5 py-0.5 rounded bg-red-50 text-red-700 border border-red-200">
                          Closed
                        </span>
                      )}
                    </div>
                    <div className="text-xs text-neutral-500 mt-0.5">{metaParts.join(" · ")}</div>
                  </div>
                  <span className="text-xs font-semibold text-swiggy-orange shrink-0">
                    View menu →
                  </span>
                </button>
              );
            })}
          </div>
        )
      ) : filteredResults.length === 0 ? (
        <div className="border border-dashed border-neutral-200 rounded-xl p-5 text-center flex flex-col gap-2 items-center">
          <p className="text-sm text-neutral-500">
            No dishes match these filters{submittedQuery ? ` for “${submittedQuery}”` : ""}.
          </p>
          <button
            type="button"
            onClick={() => {
              setMaxPrice(null);
              setQuery("");
              setDiet("all");
              runSearch("", "all");
            }}
            className="text-xs font-semibold text-swiggy-orange"
          >
            Reset filters
          </button>
        </div>
      ) : (
        <div className="flex flex-col gap-2.5 max-h-[300px] overflow-y-auto pr-0.5">
          {filteredResults.map((item) => {
            const pinned = pinnedItems.some((p) => p.id === item.id);
            const metaParts = [
              item.restaurant,
              item.restaurant_area,
              item.distance_km ? `${item.distance_km} km` : null,
              item.delivery_time,
            ].filter(Boolean);

            return (
              <div
                key={item.id}
                className={`border rounded-xl p-3 flex items-start gap-2.5 transition ${
                  pinned ? "border-swiggy-orange bg-swiggy-orange-soft/50" : "border-neutral-200"
                }`}
              >
                <DishTile name={item.name} />
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <DietBadge item={item} />
                    <RatingPill rating={item.rating} />
                    <span
                      className={`text-[10px] font-semibold px-1.5 py-0.5 rounded-full ${
                        item.health >= 4 ? "bg-green-50 text-good" : "bg-amber-50 text-warn"
                      }`}
                    >
                      Health {item.health}/5
                    </span>
                  </div>
                  <div className="font-semibold text-sm text-swiggy-dark mt-1 leading-snug">
                    {item.name}
                  </div>
                  <div className="text-[11px] text-neutral-500 mt-0.5">{metaParts.join(" · ")}</div>
                </div>
                <div className="text-right shrink-0 flex flex-col items-end gap-1.5">
                  <div className="font-tabular font-semibold text-sm">₹{item.price}</div>
                  <button
                    type="button"
                    onClick={() => onTogglePin(item)}
                    className={`text-[11px] font-semibold px-2.5 py-1 rounded-lg border transition ${
                      pinned
                        ? "bg-swiggy-orange text-white border-swiggy-orange"
                        : "border-swiggy-orange text-swiggy-orange hover:bg-swiggy-orange-soft"
                    }`}
                  >
                    {pinned ? "Pinned" : "+ Pin"}
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {pinnedItems.length > 0 && (
        <p className="text-xs text-swiggy-orange-dark bg-swiggy-orange-soft rounded-lg px-3 py-2 font-medium">
          {pinnedItems.length} pinned {pinnedItems.length === 1 ? "dish" : "dishes"} will be locked
          into your weekly plan. We’ll optimize the remaining slots around your budget.
        </p>
      )}

      <div className="flex gap-3">
        <button
          onClick={onBack}
          className="flex-1 border border-swiggy-orange text-swiggy-orange rounded-xl py-3 font-semibold"
        >
          Back
        </button>
        <button
          onClick={onBuildPlan}
          disabled={loading}
          className="flex-1 bg-swiggy-orange text-white rounded-xl py-3 font-semibold hover:bg-swiggy-orange-dark disabled:opacity-50"
        >
          {loading ? "Building…" : "Build my plan"}
        </button>
      </div>
    </div>
  );
}

import { useEffect, useState } from "react";
import { api } from "./api";
import Setup from "./screens/Setup";
import Discover from "./screens/Discover";
import Plan from "./screens/Plan";
import Checkout from "./screens/Checkout";
import Summary from "./screens/Summary";
import Chat from "./screens/Chat";

const STEPS = [
  { id: "setup", label: "Setup" },
  { id: "explore", label: "Explore" },
  { id: "plan", label: "Plan" },
  { id: "checkout", label: "Checkout" },
  { id: "summary", label: "Summary" },
  { id: "chat", label: "Ask" },
];

// Default sample: a hostel student skipping weekday dinners + Sunday lunch.
const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];
function defaultSkipped() {
  const s = {};
  for (let d = 0; d < 5; d++) s[`${d}-Dinner`] = true;
  s["6-Lunch"] = true;
  return s;
}

export default function App() {
  const [meta, setMeta] = useState(null);
  const [metaError, setMetaError] = useState(false);
  const [step, setStep] = useState("setup");
  const [monthlyBudget, setMonthlyBudget] = useState(2400);
  const [skipped, setSkipped] = useState(defaultSkipped());
  const [plan, setPlan] = useState(null);
  const [planLoading, setPlanLoading] = useState(false);
  const [diet, setDiet] = useState("all");
  const [mode, setMode] = useState("healthiest");
  const [pinnedItems, setPinnedItems] = useState([]);
  const [pickupId, setPickupId] = useState("gate");
  const [cartResult, setCartResult] = useState(null);

  useEffect(() => {
    api.meta().then(setMeta).catch(() => setMetaError(true));
  }, []);

  const weeklyBudget = Math.round((monthlyBudget * 7) / 30);

  function skippedSlots() {
    return Object.keys(skipped)
      .filter((k) => skipped[k])
      .map((k) => {
        const [dayIdx, meal] = k.split("-");
        return { day: DAYS[Number(dayIdx)], meal };
      });
  }

  async function makePlan(overrides = {}) {
    const activeDiet = overrides.diet ?? diet;
    const activeMode = overrides.mode ?? mode;
    const activePinnedSlots = overrides.pinnedSlots ?? buildPinnedSlots(pinnedItems);
    setPlanLoading(true);
    try {
      // Real Swiggy restaurant/menu data, not the mock fallback — the backend
      // still falls back to mock automatically if Swiggy MCP is unreachable.
      const result = await api.recommend(
        weeklyBudget,
        skippedSlots(),
        true,
        activeDiet,
        activeMode,
        activePinnedSlots
      );
      setPlan(result);
      setStep("plan");
    } catch (e) {
      console.error(e);
      alert("Could not reach the planner API. Is the backend running? See README.");
    } finally {
      setPlanLoading(false);
    }
  }

  function buildPinnedSlots(items) {
    const slots = skippedSlots();
    return items
      .slice(0, slots.length)
      .map((item, idx) => ({ day: slots[idx].day, meal: slots[idx].meal, item }));
  }

  async function handleDietChange(nextDiet) {
    setDiet(nextDiet);
    const currentPinned = plan
      ? plan.slots.filter((s) => s.pinned).map(({ day, meal, item }) => ({ day, meal, item }))
      : buildPinnedSlots(pinnedItems);
    await makePlan({ diet: nextDiet, pinnedSlots: currentPinned });
  }

  async function handleModeChange(nextMode) {
    setMode(nextMode);
    const currentPinned = plan
      ? plan.slots.filter((s) => s.pinned).map(({ day, meal, item }) => ({ day, meal, item }))
      : buildPinnedSlots(pinnedItems);
    await makePlan({ mode: nextMode, pinnedSlots: currentPinned });
  }

  function togglePinItem(item) {
    setPinnedItems((prev) => {
      const exists = prev.some((p) => p.id === item.id);
      if (exists) return prev.filter((p) => p.id !== item.id);
      return [...prev, item];
    });
  }

  function togglePinSlot(index) {
    if (!plan) return;
    setPlan({
      ...plan,
      slots: plan.slots.map((s, i) => (i === index ? { ...s, pinned: !s.pinned } : s)),
    });
  }

  async function reoptimizeUnlocked() {
    if (!plan) return;
    const pinned = plan.slots
      .filter((s) => s.pinned)
      .map(({ day, meal, item }) => ({ day, meal, item }));
    await makePlan({ pinnedSlots: pinned });
  }

  async function swapSlot(index, newItem) {
    const next = { ...plan, slots: plan.slots.map((s, i) => (i === index ? { ...s, item: newItem } : s)) };
    next.total = next.slots.reduce((sum, s) => sum + s.item.price, 0);
    next.avg_health = next.slots.reduce((sum, s) => sum + s.item.health, 0) / next.slots.length;
    setPlan(next);
  }

  async function confirmOrder() {
    const result = await api.cart(plan.slots, pickupId);
    setCartResult(result);
    setStep("summary");
  }

  function restart() {
    setMonthlyBudget(2400);
    setSkipped(defaultSkipped());
    setPlan(null);
    setDiet("all");
    setMode("healthiest");
    setPinnedItems([]);
    setPickupId("gate");
    setCartResult(null);
    setStep("setup");
  }

  const planContext = plan
    ? {
        weekly_budget: weeklyBudget,
        total: Math.round(plan.total),
        avg_health: Number(plan.avg_health.toFixed ? plan.avg_health.toFixed(1) : plan.avg_health),
        diet,
        mode,
        source: plan.source,
        meals: plan.slots.map((s) => ({
          day: s.day,
          meal: s.meal,
          name: s.item.name,
          restaurant: s.item.restaurant,
          price: s.item.price,
          health: s.item.health,
          pinned: !!s.pinned,
        })),
      }
    : { weekly_budget: weeklyBudget, diet, mode, skipped_count: skippedSlots().length };

  return (
    <div className="min-h-screen bg-[#F8F4EF] flex justify-center px-4 py-5">
      <div className="w-full max-w-[460px] flex flex-col gap-4">
        <header className="flex flex-col gap-3">
          <div className="flex items-baseline justify-between">
            <h1 className="font-head font-bold text-xl text-swiggy-dark">
              Mess<span className="text-swiggy-orange">Gap</span>
            </h1>
            <span className="text-[11px] uppercase tracking-wider text-neutral-500">
              Food for Thought 2.0
            </span>
          </div>

          <nav className="grid grid-cols-6 gap-1">
            {STEPS.map((s) => (
              <button
                key={s.id}
                onClick={() => {
                  if (s.id === "setup" || s.id === "chat") return setStep(s.id);
                  if (s.id === "explore") return skippedSlots().length && setStep("explore");
                  if (skippedSlots().length && plan) return setStep(s.id);
                  if (skippedSlots().length && s.id === "plan") return makePlan();
                }}
                className={`text-[11px] py-1.5 rounded-lg border font-medium transition ${
                  step === s.id
                    ? "bg-swiggy-orange text-white border-swiggy-orange"
                    : "bg-white text-neutral-500 border-neutral-200"
                }`}
              >
                {s.label}
              </button>
            ))}
          </nav>

          {plan && (
            <BudgetBar weeklyBudget={weeklyBudget} spent={plan.total} />
          )}
          {metaError && (
            <p className="text-xs text-bad bg-red-50 rounded-lg px-3 py-2">
              Can't reach the API. Using local defaults only.
            </p>
          )}
        </header>

        <main className="bg-white border border-neutral-200 rounded-2xl p-5 shadow-sm">
          {step === "setup" && (
            <Setup
              monthlyBudget={monthlyBudget}
              setMonthlyBudget={setMonthlyBudget}
              weeklyBudget={weeklyBudget}
              skipped={skipped}
              setSkipped={setSkipped}
              onContinue={() => setStep("explore")}
              loading={planLoading}
              days={meta?.days || DAYS}
              meals={meta?.meals || ["Breakfast", "Lunch", "Snacks", "Dinner"]}
            />
          )}
          {step === "explore" && (
            <Discover
              weeklyBudget={weeklyBudget}
              skipCount={skippedSlots().length}
              meals={meta?.meals || ["Breakfast", "Lunch", "Snacks", "Dinner"]}
              diet={diet}
              setDiet={setDiet}
              mode={mode}
              setMode={setMode}
              pinnedItems={pinnedItems}
              onTogglePin={togglePinItem}
              onBack={() => setStep("setup")}
              onBuildPlan={() => makePlan()}
              loading={planLoading}
            />
          )}
          {step === "plan" && !plan && (
            <div className="flex flex-col items-center gap-3 py-8 text-center">
              <p className="text-sm text-neutral-500">
                {planLoading ? "Building your weekly plan…" : "No plan built yet."}
              </p>
              {!planLoading && (
                <button
                  type="button"
                  onClick={() => makePlan()}
                  className="bg-swiggy-orange text-white text-sm font-semibold px-4 py-2 rounded-xl hover:bg-swiggy-orange-dark"
                >
                  Build my plan
                </button>
              )}
            </div>
          )}
          {step === "plan" && plan && (
            <Plan
              plan={plan}
              diet={diet}
              onDietChange={handleDietChange}
              mode={mode}
              onModeChange={handleModeChange}
              onTogglePin={togglePinSlot}
              onReoptimize={reoptimizeUnlocked}
              planLoading={planLoading}
              onBack={() => setStep("explore")}
              onContinue={() => setStep("checkout")}
              onSwap={swapSlot}
              weeklyBudget={weeklyBudget}
            />
          )}
          {step === "checkout" && plan && (
            <Checkout
              plan={plan}
              pickupId={pickupId}
              setPickupId={setPickupId}
              pickupPoints={meta?.pickup_points || []}
              deliveryAlone={meta?.delivery_fee_alone ?? 35}
              deliveryBatched={meta?.delivery_fee_batched ?? 12}
              onBack={() => setStep("plan")}
              onConfirm={confirmOrder}
            />
          )}
          {step === "summary" && plan && cartResult && (
            <Summary
              plan={plan}
              cartResult={cartResult}
              weeklyBudget={weeklyBudget}
              onEdit={() => setStep("plan")}
              onRestart={restart}
            />
          )}
          {step === "chat" && <Chat planContext={planContext} />}
        </main>

        <p className="text-center text-[11px] text-neutral-400 px-2">
          Prototype for Swiggy Food for Thought 2.0 · simulated checkout, no real orders are placed
        </p>
      </div>
    </div>
  );
}

function BudgetBar({ weeklyBudget, spent }) {
  const pct = weeklyBudget ? Math.min(100, (spent / weeklyBudget) * 100) : 0;
  const over = spent > weeklyBudget;
  return (
    <div className="bg-white border border-neutral-200 rounded-xl px-3.5 py-3 flex flex-col gap-2">
      <div className="flex justify-between text-xs text-neutral-500">
        <span>Weekly budget</span>
        <span className="font-tabular">₹{weeklyBudget.toLocaleString("en-IN")}</span>
      </div>
      <div className="flex justify-between text-sm font-tabular">
        <span>
          Planned: <strong className="font-head">₹{Math.round(spent).toLocaleString("en-IN")}</strong>
        </span>
        <span className={over ? "text-bad font-semibold" : "text-good font-semibold"}>
          {over ? "Over budget" : "On budget"}
        </span>
      </div>
      <div className="h-2.5 rounded-full bg-neutral-100 overflow-hidden">
        <div
          className={`h-full rounded-full transition-all ${over ? "bg-bad" : "bg-swiggy-orange"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  );
}
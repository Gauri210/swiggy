import { useEffect, useState } from "react";
import { api } from "./api";
import Setup from "./screens/Setup";
import Plan from "./screens/Plan";
import Checkout from "./screens/Checkout";
import Summary from "./screens/Summary";
import Chat from "./screens/Chat";

const STEPS = [
  { id: "setup", label: "Setup" },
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

  async function makePlan(dietOverride) {
    const activeDiet = typeof dietOverride === "string" ? dietOverride : diet;
    setPlanLoading(true);
    try {
      // Real Swiggy restaurant/menu data, not the mock fallback — the backend
      // still falls back to mock automatically if Swiggy MCP is unreachable.
      const result = await api.recommend(weeklyBudget, skippedSlots(), true, activeDiet);
      setPlan(result);
      setStep("plan");
    } catch (e) {
      console.error(e);
      alert("Could not reach the planner API. Is the backend running? See README.");
    } finally {
      setPlanLoading(false);
    }
  }

  async function handleDietChange(nextDiet) {
    setDiet(nextDiet);
    await makePlan(nextDiet);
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
    setPickupId("gate");
    setCartResult(null);
    setStep("setup");
  }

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

          <nav className="grid grid-cols-5 gap-1.5">
            {STEPS.map((s) => (
              <button
                key={s.id}
                onClick={() =>
                  s.id !== "setup" && s.id !== "chat" ? skippedSlots().length && setStep(s.id) : setStep(s.id)
                }
                className={`text-xs py-1.5 rounded-lg border font-medium transition ${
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
              onContinue={makePlan}
              loading={planLoading}
              days={meta?.days || DAYS}
              meals={meta?.meals || ["Breakfast", "Lunch", "Snacks", "Dinner"]}
            />
          )}
          {step === "plan" && plan && (
            <Plan
              plan={plan}
              diet={diet}
              onDietChange={handleDietChange}
              planLoading={planLoading}
              onBack={() => setStep("setup")}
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
          {step === "chat" && <Chat />}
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
export default function Checkout({
  plan,
  pickupId,
  setPickupId,
  pickupPoints,
  deliveryAlone,
  deliveryBatched,
  onBack,
  onConfirm,
}) {
  const n = plan.slots.length;
  const foodTotal = plan.total;
  const alone = n * deliveryAlone;
  const batched = n * deliveryBatched;
  const savings = alone - batched;

  return (
    <div className="flex flex-col gap-4">
      <div>
        <h2 className="font-head font-semibold text-lg text-swiggy-dark">Pickup and checkout</h2>
        <p className="text-sm text-neutral-500 mt-0.5">
          Orders from hostel students are batched to one spot, which lowers the delivery fee per
          meal.
        </p>
      </div>

      <div className="flex flex-col gap-2">
        {pickupPoints.map((p) => (
          <label
            key={p.id}
            className={`flex gap-3 items-start px-3 py-2.5 rounded-xl border cursor-pointer ${
              pickupId === p.id ? "border-swiggy-orange bg-swiggy-orange-soft" : "border-neutral-200"
            }`}
          >
            <input
              type="radio"
              name="pickup"
              className="mt-1 accent-[#FC8019]"
              checked={pickupId === p.id}
              onChange={() => setPickupId(p.id)}
            />
            <span>
              <span className="font-semibold text-swiggy-dark block">{p.name}</span>
              <span className="text-xs text-neutral-500">
                {p.distance} · {p.students_this_week} students use it this week (sample)
              </span>
            </span>
          </label>
        ))}
      </div>

      <table className="w-full text-sm font-tabular">
        <tbody>
          <Row label="Meals in plan" value={n} />
          <Row label="Food total" value={`₹${foodTotal}`} />
          <Row label={`Delivery if ordered alone (₹${deliveryAlone} each)`} value={`₹${alone}`} />
          <Row label={`Delivery with batching (₹${deliveryBatched} each)`} value={`₹${batched}`} />
          <Row label="You save on delivery" value={`₹${savings}`} highlight />
        </tbody>
      </table>

      <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2">
        Simulated: batching assumes at least 3 students share each pickup. Real pickup logistics
        are a pilot dependency.
      </p>

      <div className="flex gap-3">
        <button onClick={onBack} className="flex-1 border border-swiggy-orange text-swiggy-orange rounded-xl py-3 font-semibold">
          Back
        </button>
        <button
          onClick={onConfirm}
          className="flex-1 bg-swiggy-orange text-white rounded-xl py-3 font-semibold hover:bg-swiggy-orange-dark"
        >
          Confirm order
        </button>
      </div>
    </div>
  );
}

function Row({ label, value, highlight }) {
  return (
    <tr className="border-b border-neutral-100">
      <td className="py-2 text-neutral-600">{label}</td>
      <td className={`py-2 text-right font-semibold ${highlight ? "text-good" : "text-swiggy-dark"}`}>{value}</td>
    </tr>
  );
}

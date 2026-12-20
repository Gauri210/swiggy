// Shared Swiggy-style visual primitives (no external image URLs so cards
// always render crisply offline or on live Swiggy data).

export function VegMark({ isVeg, size = "sm" }) {
  const box = size === "sm" ? "w-3.5 h-3.5" : "w-4 h-4";
  const dot = size === "sm" ? "w-1.5 h-1.5" : "w-2 h-2";

  if (isVeg === true) {
    return (
      <span
        title="Veg"
        aria-label="Vegetarian"
        className={`inline-flex items-center justify-center ${box} rounded-[3px] border border-green-700 bg-white shrink-0`}
      >
        <span className={`${dot} rounded-full bg-green-700`} />
      </span>
    );
  }
  if (isVeg === false) {
    return (
      <span
        title="Non-veg"
        aria-label="Non-vegetarian"
        className={`inline-flex items-center justify-center ${box} rounded-[3px] border border-red-700 bg-white shrink-0`}
      >
        <span
          className="w-0 h-0"
          style={{
            borderLeft: "3px solid transparent",
            borderRight: "3px solid transparent",
            borderBottom: "5.5px solid #B91C1C",
          }}
        />
      </span>
    );
  }
  return null;
}

export function DietBadge({ item }) {
  return (
    <span className="inline-flex items-center gap-1">
      <VegMark isVeg={item.is_veg} />
      {item.jain_likely && (
        <span className="inline-block text-[10px] font-semibold px-1.5 py-0.5 rounded bg-emerald-50 text-emerald-700 border border-emerald-200 leading-none">
          Likely Jain
        </span>
      )}
    </span>
  );
}

const TILE_RULES = [
  { match: ["biryani", "pulao"], bg: "bg-orange-50 border-orange-200", emoji: "🍚" },
  { match: ["thali"], bg: "bg-amber-50 border-amber-200", emoji: "🍱" },
  { match: ["paneer", "tikka", "curry"], bg: "bg-orange-50 border-orange-200", emoji: "🍛" },
  { match: ["dal", "khichdi", "rice", "rajma", "chole"], bg: "bg-yellow-50 border-yellow-200", emoji: "🍲" },
  { match: ["roti", "paratha", "naan", "sabzi"], bg: "bg-amber-50 border-amber-200", emoji: "🫓" },
  { match: ["oats", "salad", "bowl", "sprout", "curd", "fruit"], bg: "bg-emerald-50 border-emerald-200", emoji: "🥗" },
  { match: ["wrap", "roll", "sandwich", "burger"], bg: "bg-stone-50 border-stone-200", emoji: "🌯" },
  { match: ["samosa", "chaat", "poha", "dosa", "idli", "vada"], bg: "bg-yellow-50 border-yellow-200", emoji: "🥟" },
  { match: ["chicken", "egg", "mutton", "fish", "keema"], bg: "bg-red-50 border-red-200", emoji: "🍗" },
];

export function DishTile({ name = "" }) {
  const n = name.toLowerCase();
  const rule =
    TILE_RULES.find((r) => r.match.some((kw) => n.includes(kw))) || {
      bg: "bg-neutral-50 border-neutral-200",
      emoji: "🍽️",
    };

  return (
    <div
      aria-hidden="true"
      className={`w-12 h-12 rounded-xl border ${rule.bg} flex items-center justify-center text-xl shrink-0 select-none`}
    >
      {rule.emoji}
    </div>
  );
}

export function RatingPill({ rating }) {
  if (rating === null || rating === undefined || rating === "") return null;
  const num = Number(rating);
  const tone =
    !Number.isNaN(num) && num >= 4.0
      ? "bg-green-700 text-white"
      : "bg-amber-600 text-white";
  return (
    <span className={`inline-flex items-center text-[10px] font-semibold px-1.5 py-0.5 rounded ${tone} leading-none`}>
      ★ {rating}
    </span>
  );
}

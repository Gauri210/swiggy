import { useEffect, useRef, useState } from "react";
import { api } from "../api";

const STARTERS = [
  "I'm skipping dinner tonight, what's good under ₹100?",
  "Plan my week, I skip breakfast on weekdays and have ₹600",
  "How much do I save using a pickup point for 5 orders?",
];

export default function Chat({ planContext = null }) {
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hey! Tell me which mess meals you're skipping and your budget, and I'll find something that fits — or ask me anything about pickup savings.",
    },
  ]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [unavailable, setUnavailable] = useState(false);
  const bottomRef = useRef(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  async function send(text) {
    const content = (text ?? input).trim();
    if (!content || loading) return;
    const next = [...messages, { role: "user", content }];
    setMessages(next);
    setInput("");
    setLoading(true);
    try {
      const res = await api.chat(
        next.map(({ role, content }) => ({ role, content })),
        planContext
      );
      setMessages([...next, { role: "assistant", content: res.reply }]);
      if (!res.available) setUnavailable(true);
    } catch {
      setMessages([
        ...next,
        { role: "assistant", content: "Couldn't reach the chat assistant right now. Try again in a moment." },
      ]);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="flex flex-col gap-3">
      <div>
        <h2 className="font-head font-semibold text-lg text-swiggy-dark">Ask Mess Gap</h2>
        <p className="text-sm text-neutral-500 mt-0.5">
          A chat assistant on top of the same planner — grounded in real menu data, never makes up
          dishes or prices.
        </p>
        {planContext?.meals?.length > 0 && (
          <p className="text-[11px] text-good mt-1 font-medium">
            Aware of your active {planContext.meals.length}-meal plan (₹{planContext.total} / ₹
            {planContext.weekly_budget}).
          </p>
        )}
      </div>

      {unavailable && (
        <p className="text-xs bg-amber-50 text-warn rounded-lg px-3 py-2">
          Chat isn't configured on this server (no GROQ_API_KEY set). Set one in your backend's
          environment variables to enable it — see README.md.
        </p>
      )}

      <div className="flex flex-col gap-2.5 max-h-[360px] overflow-y-auto px-0.5">
        {messages.map((m, i) => (
          <div
            key={i}
            className={`max-w-[85%] px-3.5 py-2.5 rounded-2xl text-sm leading-relaxed ${
              m.role === "user"
                ? "bg-swiggy-orange text-white self-end rounded-br-md ml-auto"
                : "bg-neutral-100 text-swiggy-dark self-start rounded-bl-md"
            }`}
          >
            {m.content}
          </div>
        ))}
        {loading && (
          <div className="bg-neutral-100 text-neutral-400 self-start px-3.5 py-2.5 rounded-2xl rounded-bl-md text-sm">
            Thinking…
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      {messages.length === 1 && (
        <div className="flex flex-col gap-1.5">
          {STARTERS.map((s) => (
            <button
              key={s}
              onClick={() => send(s)}
              className="text-left text-sm px-3 py-2 rounded-lg border border-neutral-200 text-neutral-600 hover:border-swiggy-orange hover:text-swiggy-orange-dark"
            >
              {s}
            </button>
          ))}
        </div>
      )}

      <form
        onSubmit={(e) => {
          e.preventDefault();
          send();
        }}
        className="flex gap-2"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Ask about a meal, budget, or pickup savings…"
          className="flex-1 border border-neutral-200 rounded-xl px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-swiggy-orange"
        />
        <button
          type="submit"
          disabled={loading || !input.trim()}
          className="bg-swiggy-orange text-white font-semibold rounded-xl px-4 disabled:opacity-40"
        >
          Send
        </button>
      </form>
    </div>
  );
}

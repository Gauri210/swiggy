# Mess Gap

A hostel meal-planning prototype for Swiggy's **Food for Thought 2.0**.

A student sets a weekly food budget and marks which mess meals they usually
skip. The planner builds the healthiest plan that fits the budget, lets the
student swap any meal, batches hostel orders to one pickup point for a lower
delivery fee, and shows a week-end summary.

## Stack

- **Frontend:** React (Vite) + Tailwind CSS, mobile-first (390px), Swiggy
  orange theme
- **Backend:** FastAPI — API under `/api/*` (`search`, `recommend`, `cart`,
  `chat`, `meta`), in-memory + mock JSON data. It also serves the built React
  app, so the whole thing is **one service on one origin**.
- **Swiggy MCP:** best-effort real restaurant/menu data via Swiggy's Food MCP
  server, with automatic fallback to realistic mock data if unavailable —
  see `backend/swiggy_mcp.py`
- **Checkout:** always simulated. No real order is ever placed.

## Run locally

**One server (production-style)**
```bash
./build.sh                         # builds frontend/dist
cd backend
pip install -r requirements.txt
uvicorn main:app --port 8000
```
Open http://localhost:8000 — app and API on the same origin.

**Dev with hot reload (two terminals)**
```bash
# terminal 1
cd backend && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
# terminal 2
cd frontend && npm install && npm run dev
```
Open http://localhost:5173. Vite proxies `/api` to the backend
(`BACKEND_URL` overrides the target), so no CORS or env setup is needed.

## Deploy

See [DEPLOY.md](./DEPLOY.md) — a single Render service.

## Chat assistant (Groq)

A 5th tab ("Ask") lets students chat instead of using the form screens — e.g.
"I'm skipping dinner tonight, what's good under ₹100?" It's grounded: the
model never invents a dish or price, it calls the same `search`/`recommend`
logic as the UI via Groq's tool-calling, so answers always come from real
(or mock) menu data.

1. Get a key at [console.groq.com](https://console.groq.com)
2. Set `GROQ_API_KEY` as an environment variable on your backend (locally in
   `backend/.env`, or on Render under the service's Environment tab)
3. That's it — `/api/chat` picks it up automatically.

Without a key, `/api/chat` still returns 200 with a message explaining chat
isn't configured — the rest of the app (Setup/Plan/Checkout/Summary) is
completely unaffected either way.

## Connecting real Swiggy MCP data

By default `/api/search` and `/api/recommend` use the mock menu in
`backend/data.py`, which is realistic enough for the demo on its own. To try
real data:

1. **Get a real access token (one-time, local only).** Swiggy only accepts
   `http://localhost` as an OAuth redirect URI without production approval,
   so you have to mint the token on your own laptop, not on Render:
   ```bash
   cd backend
   pip install -r requirements.txt
   python swiggy_oauth_login.py
   ```
   This opens your browser for Swiggy login (phone + OTP), then prints an
   `access_token` and `refresh_token` in your terminal.
2. **Set `SWIGGY_MCP_TOKEN`** to that `access_token` as an environment
   variable on your backend host (Render: Environment tab; locally: in
   `backend/.env`).
3. The app automatically tries live data first and falls back to mock data
   silently on any error — nothing else to configure.

**The token expires after 5 days.** When it does, re-run
`swiggy_oauth_login.py` locally and update the env var again — this app
doesn't automate refreshing. Until you set a token, or once it expires,
everything keeps working on mock data with zero visible difference to a
judge watching the demo.

This app never calls a real checkout/order-placement tool, even with a
token configured — only `search_restaurants` and `get_menu`.

## Project structure

```
messgap-app/
├── backend/
│   ├── main.py          # FastAPI app: /api/* + serves frontend/dist
│   ├── planner.py        # the budget-fitting algorithm
│   ├── swiggy_mcp.py     # best-effort live data, mock fallback
│   ├── chat.py           # Groq chat assistant, tool-calling into planner/search
│   ├── data.py           # mock menu, pickup points, survey stats
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.jsx       # app shell, state, step routing
│   │   ├── api.js        # backend client
│   │   └── screens/      # Setup, Plan, Checkout, Summary
│   └── tailwind.config.js
├── build.sh              # builds frontend/dist
├── render.yaml           # single-service deploy
└── DEPLOY.md
```

## Known limitations (intentional, for a hackathon prototype)

- Cart storage is in-memory and resets when the backend restarts.
- The "health score" for live Swiggy menu items is a keyword heuristic, not
  real nutrition data — Swiggy's API doesn't expose one.
- Pickup-point batching numbers are illustrative; replace with your actual
  survey results before submission (see `backend/data.py`'s `SURVEY_STATS`).

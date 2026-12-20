# Mess Gap

A hostel meal-planning prototype for Swiggy's **Food for Thought 2.0**.

A student sets a weekly food budget and marks which mess meals they usually
skip. The planner builds the healthiest plan that fits the budget, lets the
student swap any meal, batches hostel orders to one pickup point for a lower
delivery fee, and shows a week-end summary.

## One project, one folder

```
.
├── index.html, src/, public/      # React (Vite) + Tailwind frontend
├── package.json, vite.config.js
├── api/index.py                   # Vercel entrypoint -> FastAPI app
├── server/                        # FastAPI backend (main.py, planner.py, ...)
├── requirements.txt               # Python deps (Vercel installs these)
└── vercel.json
```

Frontend calls `/api/...` on the same origin. Checkout is always simulated.

## Run locally

**Hot reload (two terminals)**
```bash
# terminal 1 - backend
cd server && pip install -r requirements.txt && uvicorn main:app --reload --port 8000
# terminal 2 - frontend (proxies /api to :8000)
npm install && npm run dev
```
Open http://localhost:5173.

**One server (production-style)**
```bash
npm install && npm run build
cd server && uvicorn main:app --port 8000
```
Open http://localhost:8000.

## Environment variables

Local: put them in `server/.env` (copy `server/.env.example`; never commit it).
Vercel: Project Settings -> Environment Variables.

- `GROQ_API_KEY`: enables the "Ask" chat tab (without it the rest still works)
- `SWIGGY_MCP_TOKEN`: optional live Swiggy menus (mock data otherwise)

## Deploy on Vercel

1. Push this folder to GitHub (this folder = repo root).
2. vercel.com -> Add New -> Project -> import the repo. Framework: **Vite**
   (auto-detected). Leave all settings default.
3. Add `GROQ_API_KEY` under Environment Variables, then Deploy.
4. Check `https://<app>.vercel.app/api/health`, then open the site.

Caveats: carts are in-memory and don't persist between serverless calls (the
checkout confirmation still works); the filesystem is read-only, so use the
`SWIGGY_MCP_TOKEN` env var instead of `.swiggy_token.json`; slow chat/MCP calls
can hit function time limits.

## Swiggy MCP token (optional)

Swiggy only allows `http://localhost` OAuth redirects, so mint the token locally:
```bash
cd server && python swiggy_oauth_login.py
```
Set the printed `access_token` as `SWIGGY_MCP_TOKEN` (it expires after 5 days).
The app falls back to mock data on any error and never places a real order.

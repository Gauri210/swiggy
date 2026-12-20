# Deploying Mess Gap

One service: FastAPI serves the API (`/api/*`) and the built React app (`/`).

## 1. Push to GitHub

```bash
cd messgap-app
git init && git add . && git commit -m "Mess Gap prototype"
gh repo create mess-gap --public --source=. --push
```

## 2. Deploy on Render

1. [render.com](https://render.com) → New → Blueprint → select the repo.
   Render reads `render.yaml` at the repo root. (Or create a Web Service
   manually with root directory = repo root and:
   - Build: `./build.sh && pip install -r backend/requirements.txt`
   - Start: `cd backend && uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Env var `NODE_VERSION=20`)
2. Optionally set `GROQ_API_KEY` (chat) and `SWIGGY_MCP_TOKEN` (live menus).
   The app works on mock data without them.
3. Deploy, then open the service URL — that's your submission link.
   `/api/health` is a quick sanity check.

**Note:** Render's free tier sleeps after 15 minutes idle and takes ~30–60s to
wake. Open the URL a minute before recording a demo.

## Troubleshooting

- **Page shows `"frontend": "not built"` JSON:** the build step didn't produce
  `frontend/dist`. Check the build logs (Node must be available).
- **"Can't reach the API":** the service is probably asleep; reload after it wakes.
- **Frontend on a different origin** (e.g. you still host it on Vercel): set
  `VITE_API_URL` at build time and `CORS_ORIGINS` on the backend.

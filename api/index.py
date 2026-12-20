"""Vercel entrypoint: exposes the FastAPI app (backend/main.py) as a serverless
function. The React build is served by Vercel's static hosting, not by FastAPI."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))

from main import app  # noqa: E402,F401

"""Shared token persistence for Swiggy OAuth.

swiggy_oauth_login.py writes here after a successful login; swiggy_mcp.py
reads from here and updates it after a refresh. Kept as a tiny JSON file
rather than a database — this is a hackathon prototype, not a product.

File is gitignored (see .gitignore) since it holds live credentials.
"""

import json
import os

_PATH = os.path.join(os.path.dirname(__file__), ".swiggy_token.json")


def save(access_token: str, refresh_token: str | None, client_id: str) -> None:
    with open(_PATH, "w") as f:
        json.dump({
            "access_token": access_token,
            "refresh_token": refresh_token,
            "client_id": client_id,
        }, f)
    os.chmod(_PATH, 0o600)  # local-user-only; this file holds a live bearer token


def load() -> dict | None:
    if not os.path.exists(_PATH):
        return None
    try:
        with open(_PATH) as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return None

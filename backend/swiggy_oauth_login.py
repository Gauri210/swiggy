"""One-time local script to log in to Swiggy and mint an MCP access token.

Run this on your own laptop (NOT on Render) — Swiggy only accepts
`http://localhost` as a redirect URI without production approval, so this
flow has to happen locally. The token it prints is valid 5 days; paste it
into Render's SWIGGY_MCP_TOKEN env var to make your deployed backend use
real Swiggy data for the rest of that window.

Usage:
    python swiggy_oauth_login.py

It will:
  1. Start a tiny local server on http://localhost:8765
  2. Open your browser to Swiggy's login (phone + OTP)
  3. Catch the redirect, exchange the code for a token
  4. Save access_token, refresh_token and client_id to .swiggy_token.json
     (gitignored) so swiggy_mcp.py can auto-refresh when the access token
     expires, instead of silently falling back to mock data.

Docs: https://mcp.swiggy.com/builders/docs/start/authenticate/
"""

import base64
import hashlib
import http.server
import json
import secrets
import threading
import urllib.parse
import webbrowser

import httpx

import swiggy_token_store

SWIGGY_BASE = "https://mcp.swiggy.com"
REDIRECT_URI = "http://localhost:8765/callback"
SCOPE = "mcp:tools"

_result = {}
_done = threading.Event()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


class _CallbackHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path != "/callback":
            self.send_response(404)
            self.end_headers()
            return
        params = urllib.parse.parse_qs(parsed.query)
        _result["code"] = params.get("code", [None])[0]
        _result["state"] = params.get("state", [None])[0]
        _result["error"] = params.get("error", [None])[0]

        self.send_response(200)
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        if _result.get("error"):
            self.wfile.write(b"<h2>Login failed.</h2> You can close this tab and check the terminal.")
        else:
            self.wfile.write(b"<h2>Signed in.</h2> You can close this tab and go back to the terminal.")
        _done.set()

    def log_message(self, *args):
        pass  # keep the terminal quiet


def _register_client() -> str:
    """Dynamic Client Registration (RFC 7591) — most MCP clients do this
    automatically; we do it explicitly here since this is a plain script."""
    resp = httpx.post(
        f"{SWIGGY_BASE}/auth/register",
        json={
            "redirect_uris": [REDIRECT_URI],
            "client_name": "Mess Gap (local dev)",
            "token_endpoint_auth_method": "none",
            "grant_types": ["authorization_code", "refresh_token"],
            "response_types": ["code"],
        },
        timeout=10,
    )
    resp.raise_for_status()
    return resp.json()["client_id"]


def main():
    verifier = _b64url(secrets.token_bytes(32))
    challenge = _b64url(hashlib.sha256(verifier.encode()).digest())
    state = secrets.token_urlsafe(16)

    print("Registering a local client with Swiggy...")
    client_id = _register_client()

    auth_url = f"{SWIGGY_BASE}/auth/authorize?" + urllib.parse.urlencode({
        "response_type": "code",
        "client_id": client_id,
        "redirect_uri": REDIRECT_URI,
        "code_challenge": challenge,
        "code_challenge_method": "S256",
        "state": state,
        "scope": SCOPE,
    })

    server = http.server.HTTPServer(("localhost", 8765), _CallbackHandler)
    threading.Thread(target=server.handle_request, daemon=True).start()

    print("Opening your browser for Swiggy login (phone + OTP)...")
    print(f"If it doesn't open automatically, visit:\n{auth_url}\n")
    webbrowser.open(auth_url)

    _done.wait(timeout=180)
    server.server_close()

    if _result.get("error"):
        print(f"Login failed: {_result['error']}")
        return
    if not _result.get("code"):
        print("Timed out waiting for login. Run the script again.")
        return
    if _result.get("state") != state:
        print("State mismatch — possible tampering, aborting.")
        return

    print("Exchanging code for a token...")
    token_resp = httpx.post(
        f"{SWIGGY_BASE}/auth/token",
        json={
            "grant_type": "authorization_code",
            "code": _result["code"],
            "code_verifier": verifier,
            "redirect_uri": REDIRECT_URI,
            "client_id": client_id,
        },
        timeout=10,
    )
    token_resp.raise_for_status()
    tokens = token_resp.json()

    swiggy_token_store.save(
        access_token=tokens["access_token"],
        refresh_token=tokens.get("refresh_token"),
        client_id=client_id,
    )

    print("\nSuccess. Tokens saved to backend/.swiggy_token.json\n")
    print(json.dumps(tokens, indent=2))
    print("\nNext steps:")
    print("1. Running locally: nothing else to do — swiggy_mcp.py reads this file")
    print("   automatically and auto-refreshes it when the access token expires.")
    print("2. Deploying to Render: copy the 'access_token' value above and paste it")
    print("   as SWIGGY_MCP_TOKEN in your Render service's Environment tab. Render")
    print("   can't read your local .swiggy_token.json, so its auto-refresh won't")
    print("   work there — if the deployed token expires (5 days), re-run this")
    print("   script locally and update the Render env var again.")


if __name__ == "__main__":
    main()

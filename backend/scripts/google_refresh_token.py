"""One-time helper: sign in to Google once and print the refresh token for backend/.env.

Droplet uses one developer Google login for Drive and Sheets (decided 14 Dec).
Run this once from the backend folder, after GOOGLE_CLIENT_ID and
GOOGLE_CLIENT_SECRET are in backend/.env:

    python scripts/google_refresh_token.py

A browser tab opens. Sign in with the Google account Droplet should use and
allow access. The script then prints a GOOGLE_REFRESH_TOKEN=... line to paste
into backend/.env. Nothing is saved anywhere else.
"""

import secrets
import sys
import urllib.parse
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import httpx

PORT = 8765
REDIRECT_URI = f"http://127.0.0.1:{PORT}/"
SCOPES = [
    "https://www.googleapis.com/auth/spreadsheets",  # add and read rows
    "https://www.googleapis.com/auth/drive",  # list folders, create files and folders
]


def read_env() -> dict[str, str]:
    env_file = Path(__file__).resolve().parents[1] / ".env"
    values: dict[str, str] = {}
    if env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, _, value = line.partition("=")
                values[key.strip()] = value.strip().strip('"').strip("'")
    return values


def main() -> None:
    env = read_env()
    client_id = env.get("GOOGLE_CLIENT_ID")
    client_secret = env.get("GOOGLE_CLIENT_SECRET")
    if not client_id or not client_secret:
        sys.exit("Put GOOGLE_CLIENT_ID and GOOGLE_CLIENT_SECRET in backend/.env first.")

    state = secrets.token_urlsafe(16)
    result: dict[str, str] = {}

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:  # the name is set by http.server
            query = dict(urllib.parse.parse_qsl(urllib.parse.urlparse(self.path).query))
            if query.get("state") != state:
                result["error"] = "The sign-in reply didn't match. Run the script again."
            elif "error" in query:
                result["error"] = f"Google said: {query['error']}"
            else:
                result["code"] = query.get("code", "")
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this tab and go back to the terminal.")

        def log_message(self, *args) -> None:  # keep the terminal quiet
            pass

    url = "https://accounts.google.com/o/oauth2/v2/auth?" + urllib.parse.urlencode(
        {
            "client_id": client_id,
            "redirect_uri": REDIRECT_URI,
            "response_type": "code",
            "scope": " ".join(SCOPES),
            "access_type": "offline",  # ask for a refresh token
            "prompt": "consent",  # always return one, even on a second run
            "state": state,
        }
    )
    print("Opening Google sign-in. If no tab opens, paste this link into your browser:\n")
    print(url, "\n")
    webbrowser.open(url)

    server = HTTPServer(("127.0.0.1", PORT), Handler)
    while not result:
        server.handle_request()
    server.server_close()

    if "error" in result:
        sys.exit(result["error"])

    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": result["code"],
            "client_id": client_id,
            "client_secret": client_secret,
            "redirect_uri": REDIRECT_URI,
            "grant_type": "authorization_code",
        },
        timeout=20,
    )
    data = response.json()
    if response.status_code != 200 or "refresh_token" not in data:
        sys.exit(f"Google didn't return a refresh token: {data.get('error_description') or data}")

    print("Paste this line into backend/.env, then restart the backend:\n")
    print(f"GOOGLE_REFRESH_TOKEN={data['refresh_token']}")


if __name__ == "__main__":
    main()
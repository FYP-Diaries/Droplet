# Demo setup and check (12 December)

> **Update, 21 Dec:** Slack, Google and Notion now use each user's own sign-in. Section 1 and `SLACK_BOT_TOKEN` are no longer needed; see [app-setup.md](app-setup.md) instead.

The demo path: log in → create a workflow from a template → set up the Slack
message in the right-bar form → Run → the message arrives in Slack → open the
run in Run history.

Work through this list once, top to bottom, on the laptop used for the demo.

## 1. Slack app (developer token)

1. Go to https://api.slack.com/apps → **Create New App** → From scratch. Pick the demo workspace.
2. **OAuth & Permissions → Bot Token Scopes**, add: `chat:write`, `channels:read`.
   (Add `users:read` too if you will show "Send a direct message".)
3. **Install to Workspace**, then copy the **Bot User OAuth Token** (starts with `xoxb-`).
4. In Slack, open the demo channel and type `/invite @<your app name>`.
   Without this, Run fails with "The Droplet app is not in that channel."

## 2. Supabase

1. Database tables and security rules: apply Ifra's SQL files (001 to 004) in the
   Supabase SQL editor, in order.
2. **Authentication → Providers → Email**: confirm email ON, minimum password length **8**, and
   **Password requirements = Lowercase, uppercase letters, digits and symbols**. This matches the
   checklist on the sign-up screen, so Supabase and Droplet ask for the same thing.
3. **Authentication → URL Configuration**: add `http://localhost:5173/login` to Redirect URLs.
4. **Authentication → Email Templates → Reset password**: the message must contain `{{ .Token }}`
   so the email shows the code the reset screen asks for.
5. Supabase limits repeated failed logins by default; the login screen shows
   "Too many tries. Wait a minute and try again." when that happens.

## 3. Settings files (never commit these)

`backend/.env`

```
SUPABASE_URL=...
SUPABASE_ANON_KEY=...
SUPABASE_SERVICE_ROLE_KEY=...
SLACK_BOT_TOKEN=xoxb-...
```

`frontend/.env`

```
VITE_SUPABASE_URL=...            (same as SUPABASE_URL)
VITE_SUPABASE_ANON_KEY=...       (same as SUPABASE_ANON_KEY)
VITE_API_URL=http://localhost:8000
```

## 4. Start

```
cd backend
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000

cd frontend            (second terminal)
npm install
npm run dev            then open http://localhost:5173
```

Quick checks before the demo:

- http://localhost:8000/health shows `"status": "ok"`.
- `cd backend && pytest -q` passes (it uses no real services).

## 5. Dry run (do it twice)

| Step | What you should see |
|---|---|
| Sign up with a new email | "Check your email". Click the link, then log in. |
| Workflows → New workflow → choose "Slack message with the start time" | The editor opens with two steps on the canvas. |
| Click the Slack step | The right bar shows the form. The Channel list loads your Slack channels. |
| Pick the demo channel | The label at the top turns to READY. |
| Run | The bottom bar shows progress, then "See full details". |
| Slack | "Droplet run started at …" appears in the channel. |
| See full details | Run details: every step FINISHED, with times. |

## 6. If something goes wrong

| What you see | Cause | Fix |
|---|---|---|
| Channel list: "Droplet's Slack connection is not set up." | `SLACK_BOT_TOKEN` missing | Add it to `backend/.env`, restart the backend. |
| Channel list: "Please log in to continue." | Logged out or session expired | Log in again. |
| Run fails: "The Droplet app is not in that channel." | Bot not invited | `/invite @<app>` in that channel. |
| Run fails: "missing a permission it needs" | Scope missing | Add the scope, reinstall the app, copy the new token. |
| Login: "Please confirm your email first." | Link not clicked | Use "Send the link again". |
| Page says Droplet can't reach its server | Backend not running | Start uvicorn (section 4). |
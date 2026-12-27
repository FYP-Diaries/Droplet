# Setting up app sign-in (each user connects their own accounts)

Droplet no longer uses shared developer tokens. Each user connects their own
Google, Slack, Notion and other accounts on the **Apps** page. For that to work,
the team creates one *developer app* per sign-in, once, and puts its client id
and secret in `backend/.env`. Users never see these.

There are seven sign-ins. One Google sign-in covers Gmail, Calendar, Drive,
Sheets, Docs and Classroom.

| Sign-in | Needed for | When |
|---|---|---|
| Google | Gmail, Calendar, Drive, Sheets, Docs, Classroom | now |
| Slack | Slack steps | now (needs the live backend, see below) |
| Notion | Notion steps | now |
| Microsoft | Teams | now |
| Discord | Discord | now |
| GitHub | GitHub | now |
| Trello | Trello | now |

## The callback address

Every developer app asks for a *redirect URL* (also called callback URL). Use:

```
<BACKEND_URL>/api/connections/<sign-in>/callback
```

For example `http://localhost:8000/api/connections/google/callback` on a laptop,
and `https://<your-backend-host>/api/connections/google/callback` once the backend
is live. Add both where the app allows more than one.

Also set these in `backend/.env` (the live server gets its own values):

```
BACKEND_URL=http://localhost:8000
FRONTEND_URL=http://localhost:5173
FERNET_SECRET_KEY=...   # already there; tokens are encrypted with it
```

---

## Google

You can reuse the Google Cloud project from 14 Dec. The old **Desktop** client
won't work for this, so make a new **Web application** client.

1. Go to https://console.cloud.google.com and pick the Droplet project.
2. **APIs & Services → Library**. Turn on: Google Drive API, Google Sheets API,
   Gmail API, Google Calendar API, Google Docs API, Google Classroom API.
   (Turning them all on now saves a trip later.)
3. **Google Auth Platform → Audience**. Leave it on **Testing** and **External**.
   Under **Test users**, add every Google account that will connect: the team's
   accounts and any account you'll demo with (up to 100).
4. **Google Auth Platform → Clients → Create client**.
   - Application type: **Web application**. Name: `Droplet web`.
   - Authorized redirect URIs: `http://localhost:8000/api/connections/google/callback`
     (add the live one later).
   - Create, then copy the Client ID and Client secret.
5. In `backend/.env`:
   ```
   GOOGLE_CLIENT_ID=...apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=...
   ```
   You can delete `GOOGLE_REFRESH_TOKEN`; nothing reads it any more.

Things to expect while the app is in Testing:
- Google shows "Google hasn't verified this app". Click **Continue**. This is normal
  for a student project; publishing for verification takes weeks and isn't needed.
- A test user's sign-in stops working after 7 days. They reconnect on the Apps page.
- Only accounts on the test-user list can connect.
- Gmail and Calendar ask for new permissions. Anyone who connected Google before they were
  switched on has to press **Connect** once more and tick every box.

## Slack

Slack only accepts **HTTPS** redirect URLs, so Slack sign-in works against the live
backend (or a tunnel such as ngrok), not plain `http://localhost`.

1. Go to https://api.slack.com/apps. Open the Droplet app, or **Create New App → From scratch**.
2. **OAuth & Permissions → Redirect URLs → Add New Redirect URL**:
   `https://<your-backend-host>/api/connections/slack/callback`. Save.
3. Under **Bot Token Scopes**, make sure these are there: `chat:write`, `channels:read`, `users:read`, `channels:history`.
4. **Manage Distribution**: tick the checklist and **Activate Public Distribution**
   so people outside your own workspace can connect.
5. **Basic Information → App Credentials**: copy the Client ID and Client Secret into
   `backend/.env`:
   ```
   SLACK_CLIENT_ID=...
   SLACK_CLIENT_SECRET=...
   ```
   You can delete `SLACK_BOT_TOKEN`.

6. For the **New Slack message in a channel** start:
   - **Basic Information → App Credentials**: copy the **Signing Secret** into `backend/.env` as
     `SLACK_SIGNING_SECRET=...`.
   - **Event Subscriptions**: switch it on. Request URL: `https://<your-backend-host>/api/events/slack`.
     Slack checks the address straight away, so the backend must be running there.
   - Under **Subscribe to bot events**, add `message.channels`. Save, then reinstall the app if Slack asks.

After connecting, users invite the bot to a channel (`/invite @Droplet`) before
posting there or starting on its messages. The channel list says "(Droplet not invited)" until they do.
Anyone who connected Slack before `channels:history` was added must connect it again.

## Notion

1. Go to https://www.notion.so/profile/integrations → **New integration**.
2. Type: **Public**. Fill in the name (Droplet), your website (the front-end address)
   and the required links (a GitHub README link is fine for privacy policy and terms).
3. **Redirect URIs**: `http://localhost:8000/api/connections/notion/callback`
   (and the live one later). If Notion refuses the `http://` address, use the live HTTPS one.
4. Capabilities: Read content, Update content, Insert content.
5. Save, then copy the **OAuth client ID** and **OAuth client secret** into `backend/.env`:
   ```
   NOTION_CLIENT_ID=...
   NOTION_CLIENT_SECRET=...
   ```
   You can delete `NOTION_API_KEY`.

When users connect, Notion asks which pages Droplet may use. Only those pages,
and the databases inside them, appear in Droplet's lists. To add more, reconnect.

## Microsoft (Teams)

Teams can't post to a channel from a personal Microsoft account. Test with a
university (work or school) account.

1. Go to https://entra.microsoft.com → **App registrations → New registration**.
2. Supported account types: **Accounts in any organizational directory (multitenant)**.
3. Redirect URI: platform **Web**, `http://localhost:8000/api/connections/microsoft/callback`.
4. **Certificates & secrets → New client secret**. Copy the **Value** (shown once).
5. **API permissions → Add → Microsoft Graph → Delegated**: `User.Read`, `offline_access`,
   `ChannelMessage.Send`, `Team.ReadBasic.All`, `Channel.ReadBasic.All`.
6. In `backend/.env`:
   ```
   MICROSOFT_CLIENT_ID=...   # the Application (client) ID on the Overview page
   MICROSOFT_CLIENT_SECRET=...
   ```

If the university blocks students from approving apps, Microsoft shows "Need admin
approval". Then use a Microsoft 365 developer tenant instead.

## Discord

1. Go to https://discord.com/developers/applications → **New Application** (Droplet).
2. **OAuth2 → Redirects → Add Redirect**: `http://localhost:8000/api/connections/discord/callback`. Save.
3. On the same page copy the **Client ID**, and **Reset Secret** to get the Client Secret.
4. In `backend/.env`: `DISCORD_CLIENT_ID=...` and `DISCORD_CLIENT_SECRET=...`

When users connect, Discord asks which server and channel Droplet may post in.

## GitHub

GitHub OAuth apps take one callback address, so make one app for laptops and one
for the live site.

1. Go to https://github.com/settings/developers → **OAuth Apps → New OAuth App**.
2. Homepage URL: the front-end address. Authorization callback URL:
   `http://localhost:8000/api/connections/github/callback`.
3. **Generate a new client secret**, then put both in `backend/.env`:
   `GITHUB_CLIENT_ID=...` and `GITHUB_CLIENT_SECRET=...`

## Trello

Trello signs in through its own authorise page, which needs only an API key (no secret).
Trello sends the user back to the front end, at `/apps/trello`, which finishes the connection.

1. Go to https://trello.com/power-ups/admin → **New**. Name: Droplet. Pick your workspace.
2. Open the Power-Up → **API key → Generate a new API key**.
3. Under **Allowed origins**, add the front-end address, for example `http://localhost:5173`
   and later the Vercel address.
4. In `backend/.env`: `TRELLO_API_KEY=...` (leave the secret out; Droplet doesn't need it).

When users connect, Trello shows "Allow Droplet to read and write your boards". Droplet keeps
the token until the user disconnects or revokes it in Trello's settings.

## Checking it works

1. Restart the backend after editing `.env`.
2. Log in, open **Apps**, and press **Connect** on an app. Sign in on the app's page.
3. You come back to the Apps page with "Connected" and your account name on the card.
4. Open a workflow, add a step for that app: the **Account** section shows your account
   and the dropdowns list your own channels, spreadsheets or pages.

| What you see | Fix |
|---|---|
| "... sign-in isn't set up on this server yet" | The client id or secret is missing in `backend/.env`. Add it and restart. |
| Google: `Error 400: redirect_uri_mismatch` | The redirect URI in the Google client doesn't match `BACKEND_URL` exactly (http vs https, port, trailing slash). |
| Google: "Access blocked ... has not completed the Google verification process" | The account isn't a test user. Add it under Audience → Test users. |
| Slack: "redirect_uri did not match any configured URIs" | Add the exact callback URL under OAuth & Permissions, using HTTPS. |
| "Your ... sign-in has expired" on a step | Reconnect the app on the Apps page. |
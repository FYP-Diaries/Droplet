# Department demo: connect the portal from nothing (under 10 minutes)

This is the rehearsal for the custom app part of the demo: the Demo University Portal (`portal/main.py`) stands in for a department's own software. Rehearse it twice before the demo, with a stopwatch. It starts with nothing connected and ends with a portal ticket posting in Slack.
Slack must already be connected on Connected apps.

| Min | Do this | You should see |
|---|---|---|
| 0 | In `backend\.env`, set `ALLOW_LOCAL_CUSTOM_APPS=true`. Restart the backend. SQL 008 must have been run once. | |
| 1 | In a third terminal, from the repo folder: `backend\venv\Scripts\activate`, then `uvicorn portal.main:app --port 8100` | http://localhost:8100 shows `"portal": "Demo University Portal"` |
| 2 | In Droplet, open the menu under your name, then **Custom apps**, then add an app. Name: `Demo University Portal`. Web address of its API: `http://localhost:8100`. Sign-in: **API key**, sent as a header, Key name `X-API-Key`, API key `demo-portal-key`. Press **Save app**. | The app's page opens |
| 3 | Press **Test connection** (path `/`) | A success message |
| 4 | Under **Import actions from an OpenAPI file**, paste the link `http://localhost:8100/openapi.json` and preview it. Tick everything, then add. | 8 actions, including **Update an IT ticket** and **List CS assignments** |
| 5 | Under **Events from the portal**, add three events. Type the names exactly, because the templates look for them. The values each sends are listed at http://localhost:8100/droplet/events. | Three events listed |
| | `Ticket created`, sends: `id, title, description, requester_email, priority` | |
| | `Assignment created`, sends: `id, course_code, course_name, title, due_date, instructor` | |
| | `Seminar announced`, sends: `id, title, speaker, venue, starts_at, description` | |
| 6 | In the same section, copy the event address. Then press **Make a new secret** and copy the secret: it is shown only once. | |
| 7 | Stop the portal (Ctrl+C) and start it again with both values: `$env:DROPLET_EVENT_URL="<address>"; $env:DROPLET_EVENT_SECRET="<secret>"; uvicorn portal.main:app --port 8100` | |
| 8 | Go to **Workflows**, then **New workflow**, then **Education**, then **Triage new IT helpdesk tickets** | The editor opens with the portal start, AI, If / Else, Slack and Update ticket steps |
| 9 | Click the Slack step and pick the channel. Press **Activate**. | Next step says it's ready; the workflow shows as on |
| 10 | Open http://localhost:8100/docs and press **Authorize** with `demo-portal-key`. Then open **Create an IT ticket**, press **Try it out**, and send `{"title": "Wi-Fi down in Lab 3", "description": "Nobody can connect before the exam", "requester_email": "a@uni.edu", "priority": "high"}` | Within a few seconds, Run history shows a run started by **Ticket created (Demo University Portal)**, and Slack shows "Urgent IT ticket …" |

If you're short of time, skip steps 5 and 6 by doing them the day before. They are kept, and only the portal's memory resets on restart.

## If it goes wrong

| What you see | Fix |
|---|---|
| "Use a web address that starts with https://" | `ALLOW_LOCAL_CUSTOM_APPS=true` is missing from `backend\.env`, or the backend wasn't restarted |
| Saving fails with a check constraint on `base_url` | Run SQL 008 in Supabase |
| The template says the portal has no event called … | An event's name was typed differently. Remove it and add it again with the exact name from step 5 |
| Nothing happens after creating the ticket | The portal was started without the two values (step 7), or the secret was renewed after you copied it |
| Run history shows a run, but it fails at Slack | Invite the Droplet app to that channel: `/invite @Droplet` |
| To start again with clean data | `POST /demo/reset` from http://localhost:8100/docs |
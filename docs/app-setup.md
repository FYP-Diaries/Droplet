# Setting up Slack direct messages and Notion (developer tokens)

Until per-user sign-in is built, every Droplet user shares one Slack app and one
Notion integration, set up once by the team.

## Slack: "Send a direct message"

1. In your Slack app (https://api.slack.com/apps) → **OAuth & Permissions**, add the bot scope `users:read`.
2. Click **Reinstall to Workspace** and copy the new Bot User OAuth Token into `SLACK_BOT_TOKEN` in `backend/.env`.
3. Restart the backend. The step's **Person** list now shows the workspace's members.

## Notion: "Add a row to a database" and "Create a page"

1. Go to https://www.notion.so/profile/integrations → **New integration** (internal). Pick the team workspace.
2. Copy the **Internal Integration Secret** into `NOTION_API_KEY` in `backend/.env`, then restart the backend.
3. In Notion, open each database and page Droplet should use → **...** menu → **Connections** → add the integration.
   Only shared items appear in the step's **Database** and **Inside page** lists.

| What you see | Fix |
|---|---|
| "Droplet's Notion connection is not set up." | `NOTION_API_KEY` is missing. Add it and restart. |
| The list is empty | Share the database or page with the integration (step 3). |
| "Droplet isn't allowed to use that Notion page." | Same: share it with the integration. |
| "Droplet couldn't message that person." | The person left the workspace, or the app was not reinstalled after adding `users:read`. |
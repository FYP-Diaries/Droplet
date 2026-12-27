# Gmail

## What it is

A workflow can start when a new email arrives in your Gmail inbox. Droplet only reads your email; it can't send any yet.

## How to use it

1. Connect Google on the Apps page.
2. Add the start step **New email in Gmail**.
3. Use the sender, the subject and the email text in later steps.
4. Press **Activate**.

Droplet checks every 5 minutes. Each new email starts its own run, and emails that were already there don't count.

## Common problems

- **Nothing happened when an email came in.** Wait up to 5 minutes. Then check that the workflow is on and that the email is in the inbox, not in spam.
- **"Droplet doesn't have permission for this".** You connected Google before Gmail was added. Connect Google again and tick every box.
- **Too many runs.** Every email counts toward your 15 runs a day. An If / Else doesn't lower that number.
- **"Google hasn't verified this app".** This is normal while Droplet is in testing. Choose Continue.
- **Google says access is blocked.** Your email has to be added as a test user first. Ask the Droplet team.
- **The sign-in stopped working after a week.** Google ends test sign-ins after 7 days. Connect Google again.
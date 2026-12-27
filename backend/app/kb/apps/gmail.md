# Gmail

## What it is

Droplet can send emails from your own Gmail, and a workflow can start when a new email arrives in your inbox.

## How to use it

1. Connect Google on the Apps page.
2. To send: add **Send an email**. Fill in To, the subject and the email text. Results from earlier steps can go in any of them. Separate several addresses with commas, up to 50.
3. To start on new email: add the start step **New email in Gmail**, use the sender, subject and text in later steps, and press **Activate**.

Emails go out from your address and appear in your Sent folder. Droplet checks for new email every 5 minutes. Each new email starts its own run, and emails that were already there don't count.

## Common problems

- **"... isn't an email address".** Check the To and Cc boxes. A result from an earlier step may hold a name instead of an address.
- **Nothing happened when an email came in.** Wait up to 5 minutes. Check that the workflow is on and the email is in the inbox, not spam.
- **"Droplet doesn't have permission for this".** You connected Google before sending was added. Connect Google again and tick every box.
- **Too many runs.** Every email counts toward your daily runs.
- **"Google hasn't verified this app".** This is normal while Droplet is in testing. Choose Continue.
- **Google says access is blocked.** Your email has to be added as a test user first. Ask the Droplet team.
- **The sign-in stopped working after a week.** Google ends test sign-ins after 7 days. Connect Google again.
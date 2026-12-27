# Google Calendar

## What it is

A workflow can start a set time before an event on your calendar. Droplet can't add or list events yet.

## How to use it

1. Connect Google on the Apps page.
2. Add the start step **Calendar event starts soon**.
3. Pick the calendar and how many minutes before the event to start, from 5 up to 1,440 (one day).
4. Use the event title and start time in later steps, and press **Activate**.

Droplet checks every 5 minutes, so it can start up to about 5 minutes later than you chose.

## Common problems

- **An all-day event didn't start it.** All-day events have no start time, so they don't count.
- **An event started it twice.** An event that is moved to a new time counts again.
- **"Droplet doesn't have permission for this".** Connect Google again and tick every box.
- **"Google hasn't verified this app".** This is normal while Droplet is in testing. Choose Continue.
- **Google says access is blocked.** Your email has to be added as a test user first. Ask the Droplet team.
- **The sign-in stopped working after a week.** Google ends test sign-ins after 7 days. Connect Google again.
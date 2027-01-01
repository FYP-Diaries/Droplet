# Google Calendar

## What it is

Droplet can add events to your calendar, list your upcoming events, and start a workflow a set time before an event.

## How to use it

1. Connect Google on the Apps page.
2. **Create an event**: pick the calendar, give a title, a start time and a length. Details, a place and guests' emails are optional. Guests get Google's invitation email.
3. **List upcoming events**: pick the calendar, how many events and how many days ahead. Later steps can use the events as text, the count, or the list in a For each item step.
4. **Calendar event starts soon**: a start step. Pick the calendar and how many minutes before (5 to 1,440), then press **Activate**.

Times typed in the form use the calendar's own time zone. Droplet checks for events starting soon every 5 minutes, so it can be up to 5 minutes late.

## Common problems

- **"Starts must be a date and time".** A result from an earlier step wasn't a date. Use a date like 2026-12-28 09:30.
- **An all-day event didn't start it.** All-day events have no start time, so they don't count.
- **An event started it twice.** An event moved to a new time counts again.
- **"Droplet doesn't have permission for this".** Connect Google again and tick every box.
- **"Google hasn't verified this app".** This is normal while Droplet is in testing. Choose Continue.
- **The sign-in stopped working after a week.** Google ends test sign-ins after 7 days. Connect Google again.
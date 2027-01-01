# Google Sheets

## What it is

Droplet can add a row to a sheet, read rows from it, and start a workflow when a new row is added.

## How to use it

1. Connect Google on the Apps page.
2. To write, add **Add a row**, pick the spreadsheet and type one value per line, in column order.
3. To read, add **Read rows** and choose how many, up to 200. Leave "The first row is a header" on to skip the titles.
4. To start from a sheet, use **New row in Google Sheets** and press **Activate**. Droplet checks every 5 minutes.

Leave the sheet name empty to use the first tab. Use the rows you read in a For each item step to repeat something for every row.

## Common problems

- **A new row didn't start the workflow.** Only rows added below the last one count. Changing an old row or adding one in the middle doesn't work the same way.
- **"A setting in this step isn't right".** Check the sheet name. It must match the tab's name exactly.
- **The list has too many items.** For each item takes up to 50. Read fewer rows.
- **"Google hasn't verified this app".** This is normal while Droplet is in testing. Choose Continue.
- **Google says access is blocked.** Your email has to be added as a test user first. Ask the Droplet team.
- **The sign-in stopped working after a week.** Google ends test sign-ins after 7 days. Connect Google again.
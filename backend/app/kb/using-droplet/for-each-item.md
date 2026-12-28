# For each item

## What it is

For each item repeats steps once for every item in a list, such as the rows of a sheet.

## How to use it

1. Add a step that gives a list, such as **Read rows** from Google Sheets.
2. Add **For each item** and pick that list in **List to go through**.
3. Wire the steps to repeat to the **Each** exit.
4. Wire steps that should run once at the end to the **Done** exit.

Inside the repeated steps you can use the current item and its number. A list can have up to 50 items. You can also type a list, with one item per line or separated by commas.

## Common problems

- **"The list to go through isn't a list".** Pick a result that is a list, such as Rows.
- **"The list has ... items".** The limit is 50. Read fewer rows in the step before.
- **"A For each item can't sit inside another one yet".** Use two workflows instead.
- **Nothing was repeated.** The list was empty, so the repeated steps were skipped.

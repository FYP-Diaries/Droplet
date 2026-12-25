# Ways to start a workflow

## What it is

Every workflow has one start step. It decides when the workflow runs: when you press Run, at set times, or when something happens in an app.

## How to use it

- **Run by hand:** the workflow runs when you press **Run**.
- **On a schedule:** it runs every hour, every day at a time, or every week on the days you choose. Times are in your time zone.
- **From an app:** it runs when something new happens, such as a new email. Droplet asks the app every few minutes, so it can start a few minutes late.

Schedules and app starts only work once you press **Activate**. Press **Switch off** to stop them. You can have 3 scheduled workflows switched on at once.

With an app start, only things that happen after you press Activate count. Older emails, rows and events never start a run. Each new item starts its own run.

## Common problems

- **Activate is greyed out.** The workflow starts with Run by hand. Press Run instead, or change the start step.
- **Run is greyed out.** The workflow starts from an app. Press Activate, then make something happen in the app.
- **"You can have 3 scheduled workflows switched on at once".** Switch one off first.
- **A scheduled time was missed.** If Droplet was offline at that time, the workflow runs once when it is back.
- **The workflow switched itself off.** Droplet switches it off when an edit leaves it with a problem. Fix the problem and press Activate again.

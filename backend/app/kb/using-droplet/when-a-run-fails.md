# When a run fails

## What it is

If a step fails, Droplet stops the run and tells you which step it was, what went wrong and how to fix it.

## How to use it

1. Open **Run history** and click the run.
2. Find the step marked as failed, and read **How to fix it**.
3. For a fuller answer in plain words, press **Explain this failure**. The Droplet assistant reads what went wrong and says what to do.
4. Open the workflow, fix that step, and run it again.

To have Droplet try a step again by itself, open the step and switch on **Try again if this step fails**. Pick how many times (up to three) and how long to wait. Droplet only tries again when trying could help, such as when an app didn't answer or asked to slow down. A wrong setting is never retried.

To carry on when a step still fails, open the step, find **If it still fails** and choose **Skip this step and continue**.

## Common problems

- **"Droplet couldn't sign in to the app".** Reconnect the app on the Connected apps page.
- **"The app didn't allow this".** Your account can't see or change what the step uses. Ask its owner for access, or pick something else.
- **"Something this step uses is missing".** It was renamed or deleted. Open the step and pick it again.
- **"A setting in this step isn't right".** Open the step and check its form.
- **"The app asked Droplet to slow down".** Wait a minute and run again.
- **"Droplet couldn't reach the app" or "The app had a problem on its side".** This is usually brief. Run again in a moment.
- **"This took too long".** Runs stop after 3 minutes. Split the work into smaller workflows.
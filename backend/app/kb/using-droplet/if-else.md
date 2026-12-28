# If / Else

## What it is

If / Else checks a result from an earlier step and sends the run down the Yes path or the No path.

## How to use it

1. Add **If / Else** and wire the earlier step into it.
2. Add a rule: choose a result, choose how to compare it, and type what to compare it with.
3. Add up to 5 rules, and choose whether all of them or any of them must be true.
4. Draw a wire from **Yes** and, if you need it, from **No**.

You can compare text (is, contains, is empty), numbers (is more than, is at least) and yes or no answers.

## Common problems

- **"Nothing happens when the answer is No".** This is only a note. Leave the No path empty if you don't need it.
- **"... is not a number".** The rule compares numbers, but the result is text. Change the rule to compare text, or pick another result.
- **Steps on one path show as skipped.** That is normal. Only the path that was chosen runs.

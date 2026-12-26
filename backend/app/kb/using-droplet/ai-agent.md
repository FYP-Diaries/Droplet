# AI Agent

## What it is

The AI Agent step reads results from earlier steps and answers in the form you choose. It can summarise an email, decide yes or no, or pick from a list.

## How to use it

1. Add **AI Agent** and wire the earlier step into it.
2. In **What should the agent do?**, write one clear instruction and add the results it should read.
3. Choose the answer type: text, yes or no, a number, or one option from a list.
4. For text, choose a short, medium or long answer.

Use the answer in later steps. An If / Else after a yes or no answer is a good way to choose what happens next.

The agent only gives an answer. It can't change your workflow or use apps by itself.

## Common problems

- **"You've used all 15 runs and AI calls for today".** Each AI answer counts toward the same 15 a day as your runs. They reset at midnight.
- **"The AI didn't answer yes or no" or "with a number".** Make the instruction shorter and ask one question only.
- **"The AI's answer wasn't one of the options".** Make the options clearly different from each other.

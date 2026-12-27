# Slack

## What it is

Droplet can post in a Slack channel, send one person a direct message, and start a workflow when someone posts in a channel.

## How to use it

1. Connect Slack on the Apps page.
2. In Slack, open the channel and type **/invite @Droplet**.
3. Add **Send a message to a channel**, pick the channel and write the message.

**Send a direct message** works the same way, with a person instead of a channel. Messages come from the Droplet app, not from you.

To start on new messages, add the start step **New Slack message in a channel**, pick the channel and press **Activate**. Droplet must be invited to that channel too. Messages from bots, edits and people joining don't count.

## Common problems

- **"The Droplet app isn't in that channel".** Invite it with /invite @Droplet, then run again. Channels it isn't in say "(Droplet not invited)" in the list.
- **A channel isn't in the list.** Only public channels are listed.
- **New messages don't start the workflow.** You connected Slack before this start was added. Connect Slack again, and check that Droplet is in the channel.
- **"That channel has been archived".** Pick another channel.
- **"The message is too long for Slack".** Shorten it, or send it in two steps.
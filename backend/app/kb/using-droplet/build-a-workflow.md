# Build a workflow

## What it is

A workflow is a set of steps joined by wires. It starts with one start step, and the steps after it run in the order of the wires.

## How to use it

1. Open **Workflows** and start a new one from a template or a blank canvas.
2. Open **Add a step** on the left. Drag a step onto the canvas, or click it to add it after the last step.
3. Draw a wire from one step to the next.
4. Click a step to open its settings on the right, and fill in the form.
5. Follow **Next step** at the bottom of the editor until it says you are all set.

Droplet saves your changes a moment after you make them. **Save** saves straight away.

To use a result from an earlier step, wire that step in first. Its results then appear under text boxes that accept them.

Keyboard shortcuts: Ctrl + Z undoes, Ctrl + Shift + Z redoes, Ctrl + D copies the selected step, and Delete removes the selected step or wire.

## Common problems

- **A step "isn't connected yet".** Draw a wire into it from the step that should run before it.
- **"These steps loop back on themselves".** Delete one of the red wires. To repeat steps, use For each item.
- **"A workflow can only start one way".** Delete the extra start step.
- **"A workflow can have up to 7 steps".** Delete steps, or split the work into two workflows.

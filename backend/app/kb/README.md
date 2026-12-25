# Help pages

One short page per topic, in plain words. The Help page shows them, the
assistant looks them up, and the assistant's training examples are drafted
from them. So a page may only say what Droplet does today.

- `using-droplet/`: the editor, starts, logic, AI Agent, limits, errors, templates (Ifra)
- `apps/`: one page per app, named after its connector folder (Fayzan)

Every page has a title and the same three headings: **What it is**, **How to
use it** and **Common problems**. When a feature changes, change its page in
the same patch. `tests/test_kb.py` checks the shape and the limits.

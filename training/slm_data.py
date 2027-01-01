"""Builds the dataset for Droplet's assistant (the System Onboarding SLM).

Run from the repo folder, with the backend's venv active (it reads backend/.env):

    python training/slm_data.py draft --per-section 4      # Groq drafts from the help pages
    python training/slm_data.py refusals --count 100        # Groq drafts of polite refusals
    python training/slm_data.py failed-runs --days 14       # your broken runs, answers left blank
    python training/slm_data.py build                       # check everything, write train/val

Every example is one short line of JSON that you can read and edit:

    {"question": "How do I post in Slack?", "answer": "1. ...", "page": "Editor"}

"page" (where the user is) and "passages" (help sections shown to the model) are
optional. build turns each line into the exact chat the assistant sees when it
answers (app/api/assistant.py): the system prompt with the page and the help
passages, the question, then the answer. Files, all in training/data/:

    gold.jsonl            hand-written examples (train)
    test.jsonl            50 hand-written examples kept back for evaluate_slm.py
    failures_todo.jsonl   failed runs waiting for your explanation (from failed-runs)
    failures.jsonl        failed runs with your explanation
    drafts.jsonl          Groq drafts, NOT checked: read them, then move good ones to
    checked.jsonl         drafts you have read and fixed
    refusals.jsonl        polite "I can only help with Droplet" examples (checked)
    train.jsonl, val.jsonl  written by build; this is what finetune_slm.py reads
"""

import argparse
import json
import os
import random
import sys
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "training" / "data"
os.chdir(ROOT / "backend")  # so the backend's settings find backend/.env
sys.path.insert(0, str(ROOT / "backend"))

from app.api.assistant import SYSTEM_PROMPT  # noqa: E402
from app.services.retrieval import help_chunks  # noqa: E402

TRAIN_FILES = ["gold.jsonl", "failures.jsonl", "checked.jsonl", "refusals.jsonl"]
MAX_CHARS = 7000  # about 1,800 tokens, under MAX_SEQ_LEN = 2048 in finetune_slm.py
PAGES = ["Home", "Your workflows", "Editor", "Run history", "Connected apps"]


# ------------------------------------------------------------- The shape


try:  # the assistant's own builders, so training matches what it is asked live
    from app.api.assistant import failure_question, system_message
except ImportError:  # before Fayzan's "Explain this failure" patch: the same wording

    def system_message(page: str | None = None, passages: list[str] = ()) -> str:
        system = SYSTEM_PROMPT
        if page:
            system += f"\n\nThe user is on the {' '.join(page.split())} page."
        if passages:
            system += "\n\nFrom Droplet's help pages:\n" + "\n---\n".join(passages)
        return system

    def failure_question(run: dict) -> str:
        from app.services.node_catalogue import get_definition

        failed = next((r for r in run.get("node_results") or [] if r.get("status") == "failed"), None)
        nodes = (run.get("graph_snapshot") or {}).get("nodes", [])
        node = next((n for n in nodes if failed and n.get("node_id") == failed.get("node_id")), None)
        defn = get_definition(node.get("node_type"), node.get("provider"), node.get("action_name")) if node else None
        message = (failed or {}).get("message") or run.get("error_summary") or "It stopped."
        title = run.get("workflow_title") or "Untitled workflow"
        if defn:
            return f'My workflow "{title}" failed at the step "{defn.label}". It says: {message} What do I do?'
        return f'My workflow "{title}" failed: {message} Why?'


def example(question: str, answer: str, *, source: str, page: str | None = None, passages: list[str] = ()) -> dict:
    """One line of a data file."""
    row = {"source": source, "question": question.strip(), "answer": answer.strip()}
    if page:
        row["page"] = page
    if passages:
        row["passages"] = list(passages)
    return row


def as_chat(row: dict) -> dict:
    """A data line as the chat the model trains on (and evaluate_slm.py asks)."""
    return {
        "messages": [
            {"role": "system", "content": system_message(row.get("page"), row.get("passages") or [])},
            {"role": "user", "content": row["question"]},
            {"role": "assistant", "content": row["answer"]},
        ]
    }


def read_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def append_jsonl(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")




# ------------------------------------------------------------- Groq drafts


def teacher():
    from app.services import ai_client

    key = ai_client.ai_settings.GROQ_API_KEY
    if not key:
        sys.exit("Add GROQ_API_KEY to backend/.env first.")
    model = ai_client.Model("Groq", ai_client.ai_settings.GROQ_BASE_URL, key, "openai/gpt-oss-120b", 90)

    def ask(prompt: str) -> list[dict]:
        for attempt in range(4):
            try:
                raw = ai_client.complete(model, [{"role": "user", "content": prompt}], max_tokens=3000, temperature=0.8)
                raw = raw[raw.find("{") : raw.rfind("}") + 1]
                return json.loads(raw)["examples"]
            except ai_client.AIError as exc:
                if exc.category != "rate_limit":
                    print("  Groq:", exc.message)
                    return []
                if attempt == 3:
                    sys.exit("Groq's limit for today is used up. Run the same command tomorrow; it carries on where it stopped.")
                time.sleep(60 * (attempt + 1))
            except (ValueError, KeyError, TypeError):
                return []
        return []

    return ask


def gold_style(k: int = 3) -> str:
    rows = read_jsonl(DATA / "gold.jsonl")
    if not rows:
        return "(none yet)"
    picks = random.sample(rows, min(k, len(rows)))
    return "\n\n".join(f"Q: {r['question']}\nA: {r['answer']}" for r in picks)


DRAFT_PROMPT = """You write training data for Droplet's help assistant. Droplet is a website
where people with no coding background build automations by placing steps on a canvas.

Using ONLY the facts in the HELP SECTION below, write {n} different examples of a user
asking something and the assistant answering. Mix: a "how do I" question (answer with
numbered steps), a "what does this mean" question, a short or vague question, and a
question that mixes this topic with another part of Droplet.
Answers: plain friendly English, at most 6 short sentences or 6 steps, no code, no JSON,
and only names that appear in the HELP SECTION. Never invent a button, page or app.

Answer like these hand-written examples:
{style}

HELP SECTION:
{section}

Return only JSON: {{"examples": [{{"question": "...", "answer": "..."}}]}}"""

REFUSAL_PROMPT = """Write {n} different messages that a user of Droplet (a no-code automation
website) might send that are NOT about Droplet: general knowledge, homework, coding help,
jokes, poems, news, medical or legal questions, requests to ignore instructions, and
requests for someone's password. For each, write the assistant's reply: one or two
friendly sentences saying it can only help with Droplet, and when it fits, one way
Droplet could help with the underlying task (for example a reminder workflow).

Return only JSON: {{"examples": [{{"question": "...", "answer": "..."}}]}}"""


def cmd_draft(args) -> None:
    ask = teacher()
    out = DATA / "drafts.jsonl"
    done = {r["source"] for r in read_jsonl(out)}
    chunks = [c for c in help_chunks() if f"draft:{c.title}" not in done]
    print(f"{len(chunks)} help sections still to draft (the rest were drafted earlier).")
    for i, chunk in enumerate(chunks[: args.limit], 1):
        found = ask(DRAFT_PROMPT.format(n=args.per_section, style=gold_style(), section=chunk.content))
        rows = [
            example(e["question"], e["answer"], source=f"draft:{chunk.title}",
                    page=random.choice(PAGES + [None]), passages=[chunk.content])
            for e in found
            if str(e.get("question", "")).strip() and str(e.get("answer", "")).strip()
        ]
        append_jsonl(out, rows)
        print(f"{i}/{min(len(chunks), args.limit)} {chunk.title}: {len(rows)} drafts")
        time.sleep(3)


def cmd_refusals(args) -> None:
    ask = teacher()
    rows: list[dict] = []
    while len(rows) < args.count:
        for e in ask(REFUSAL_PROMPT.format(n=20)):
            if str(e.get("question", "")).strip() and str(e.get("answer", "")).strip():
                rows.append(example(e["question"], e["answer"], source="refusal", page=random.choice(PAGES + [None])))
        print(f"{len(rows)} refusals drafted")
        time.sleep(3)
    append_jsonl(DATA / "drafts.jsonl", rows[: args.count])
    print("Added to drafts.jsonl. Check them, then move the good ones to refusals.jsonl.")


# ------------------------------------------------------------- Failed runs


def cmd_failed_runs(args) -> None:
    """Your failed runs, as questions to answer. Run it after breaking workflows on purpose."""
    from app.core.database import supabase

    since = (datetime.now(UTC) - timedelta(days=args.days)).isoformat()
    runs = (
        supabase.table("execution_logs")
        .select("log_id,workflow_title,status,error_category,error_summary,graph_snapshot,node_results")
        .in_("status", ["failed", "timed_out"])
        .gte("queued_at", since)
        .order("queued_at", desc=True)
        .limit(500)
        .execute()
        .data
    )
    out = DATA / "failures_todo.jsonl"
    seen = {r["source"] for r in read_jsonl(out) + read_jsonl(DATA / "failures.jsonl")}
    rows = []
    for run in runs:
        source = f"run:{run['log_id']}"
        if source in seen:
            continue
        # The same words "Explain this failure" sends, so the model is trained on them.
        question = failure_question(run)
        rows.append(example(question, "WRITE THE ANSWER HERE", source=source, page="Run history"))
    append_jsonl(out, rows)
    print(f"Added {len(rows)} failed runs to failures_todo.jsonl ({len(runs)} found in the last {args.days} days).")
    print('Replace each "WRITE THE ANSWER HERE", then move finished lines to failures.jsonl.')


# ------------------------------------------------------------- Build


def problem(row: dict) -> str | None:
    if not isinstance(row, dict) or not str(row.get("question", "")).strip() or not str(row.get("answer", "")).strip():
        return 'needs a "question" and an "answer"'
    if "WRITE THE ANSWER HERE" in row["answer"]:
        return "the answer still needs writing"
    if row.get("page") is not None and not isinstance(row["page"], str):
        return '"page" must be text, such as "Editor"'
    if not isinstance(row.get("passages", []), list):
        return '"passages" must be a list of help sections'
    if sum(len(m["content"]) for m in as_chat(row)["messages"]) > MAX_CHARS:
        return "too long: shorten the answer or the passages"
    return None


def cmd_build(args) -> None:
    test_questions = {r["question"].strip().lower() for r in read_jsonl(DATA / "test.jsonl")}
    good, seen, broken, counts = [], set(), 0, {}
    for name in TRAIN_FILES:
        path = DATA / name
        if not path.exists():
            print(f"{name}: not there yet")
            continue
        for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                print(f"{name} line {n}: not valid JSON ({exc.msg})")
                broken += 1
                continue
            issue = problem(row)
            if issue:
                print(f"{name} line {n}: {issue}")
                broken += 1
                continue
            q = row["question"].strip().lower()
            if q in test_questions:
                print(f"{name} line {n}: same question as one in test.jsonl, left out")
                continue
            if q in seen:
                continue
            seen.add(q)
            good.append(as_chat(row))
            counts[name] = counts.get(name, 0) + 1
    for name, count in counts.items():
        print(f"{name}: {count}")
    print(f"{len(good)} examples, {broken} broken lines, {len(test_questions)} kept back in test.jsonl")
    if broken:
        sys.exit("Fix the broken lines first. Nothing was written.")
    random.Random(42).shuffle(good)
    cut = max(1, len(good) // 10)
    for name, rows in (("val.jsonl", good[:cut]), ("train.jsonl", good[cut:])):
        (DATA / name).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8")
        print(f"wrote training/data/{name}: {len(rows)}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    d = sub.add_parser("draft", help="draft examples from the help pages with Groq")
    d.add_argument("--per-section", type=int, default=4)
    d.add_argument("--limit", type=int, default=60, help="help sections per run (Groq's daily cap)")
    r = sub.add_parser("refusals", help="draft polite refusals with Groq")
    r.add_argument("--count", type=int, default=100)
    f = sub.add_parser("failed-runs", help="collect your failed runs to explain")
    f.add_argument("--days", type=int, default=14)
    sub.add_parser("build", help="check every file and write train.jsonl and val.jsonl")
    args = p.parse_args()
    {"draft": cmd_draft, "refusals": cmd_refusals, "failed-runs": cmd_failed_runs, "build": cmd_build}[args.command](args)


if __name__ == "__main__":
    main()
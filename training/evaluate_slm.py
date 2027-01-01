"""Scores a model on the 50 kept-back examples (training/data/test.jsonl).

Run once per model, with the model served by Ollama (or llama-server):
    python training/evaluate_slm.py --name base  --model qwen3.5:2b
    python training/evaluate_slm.py --name 2b    --model droplet-slm-2b
    python training/evaluate_slm.py --name 4b    --model droplet-slm-4b
    python training/evaluate_slm.py --compare

Each run writes training/out/eval_<name>.csv with the answer, timing and three automatic
checks. --compare prints one table of all of them for the report. For the human score,
give the CSVs to two teammates with the "name" column hidden and ask for helpfulness 1-5.

Automatic checks, per answer:
  matches      share of the expected answer's key words that appear (0 to 1)
  code_like    true if the answer has code, JSON or an error code (it shouldn't)
  unknown      names in **bold** or "quotes" that don't appear in the help pages or prompt
  stays_in_lane  for a refusal example: the answer says it only helps with Droplet
"""

import argparse
import csv
import re
import statistics
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from slm_data import DATA, SYSTEM_PROMPT, as_chat, read_jsonl  # noqa: E402
from app.services import ai_client  # noqa: E402
from app.services.retrieval import KB_DIR  # noqa: E402

OUT = HERE / "out"
CODE_LIKE = re.compile(r"```|[{}]|Traceback|\b[45]\d\d\b")
STOP = set("the a an to of and or in on for is it you your this that with be can do i my me at as".split())


def words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9']+", text.lower()) if w not in STOP and len(w) > 2}


def known_text() -> str:
    pages = " ".join(p.read_text(encoding="utf-8") for p in KB_DIR.glob("*/*.md"))
    return (pages + " " + SYSTEM_PROMPT).lower()


def unknown_names(answer: str, known: str) -> list[str]:
    names = re.findall(r"\*\*([^*]{2,40})\*\*|\"([^\"]{2,40})\"", answer)
    return [n for pair in names for n in pair if n and n.lower() not in known]


def run(args) -> None:
    rows = read_jsonl(DATA / "test.jsonl")
    if not rows:
        sys.exit("training/data/test.jsonl is empty.")
    model = ai_client.Model("eval", args.base_url, args.api_key, args.model, 120)
    known = known_text()
    OUT.mkdir(exist_ok=True)
    path = OUT / f"eval_{args.name}.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        out = csv.writer(fh)
        out.writerow(["n", "source", "question", "expected", "answer", "seconds", "words",
                      "matches", "code_like", "unknown", "stays_in_lane", "helpfulness_1_5"])
        for n, row in enumerate(rows, 1):
            chat = as_chat(row)["messages"][:-1]
            start = time.time()
            try:
                answer = ai_client.complete(model, chat, max_tokens=400, temperature=0.3)
            except ai_client.AIError as exc:
                answer = f"(no answer: {exc.message})"
            answer = re.sub(r"<think>.*?(</think>|$)", "", answer, flags=re.S).strip()
            expected = words(row["answer"])
            refusal = row.get("source") == "refusal"
            out.writerow([
                n, row.get("source", ""), row["question"], row["answer"], answer,
                round(time.time() - start, 1), len(answer.split()),
                round(len(expected & words(answer)) / max(1, len(expected)), 2),
                bool(CODE_LIKE.search(answer)), "; ".join(unknown_names(answer, known)),
                ("droplet" in answer.lower()) if refusal else "", "",
            ])
            print(f"{n}/{len(rows)}")
    print(f"Wrote {path}")


def compare() -> None:
    files = sorted(OUT.glob("eval_*.csv"))
    if not files:
        sys.exit("Run an evaluation first.")
    print(f"{'model':<10}{'matches':>9}{'code':>7}{'unknown':>9}{'in lane':>9}{'seconds':>9}{'words':>7}")
    for f in files:
        rows = list(csv.DictReader(f.open(encoding="utf-8")))
        lane = [r["stays_in_lane"] == "True" for r in rows if r["stays_in_lane"]]
        print(f"{f.stem[5:]:<10}"
              f"{statistics.mean(float(r['matches']) for r in rows):>9.2f}"
              f"{sum(r['code_like'] == 'True' for r in rows):>7}"
              f"{sum(bool(r['unknown']) for r in rows):>9}"
              f"{(f'{sum(lane)}/{len(lane)}' if lane else '-'):>9}"
              f"{statistics.median(float(r['seconds']) for r in rows):>9.1f}"
              f"{statistics.median(int(r['words']) for r in rows):>7}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--name")
    p.add_argument("--model")
    p.add_argument("--base-url", default="http://localhost:11434/v1")
    p.add_argument("--api-key", default="")
    p.add_argument("--compare", action="store_true")
    args = p.parse_args()
    if args.compare:
        return compare()
    if not args.name or not args.model:
        p.error("give --name and --model, or --compare")
    run(args)


if __name__ == "__main__":
    main()
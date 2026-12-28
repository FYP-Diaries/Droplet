"""The help pages keep one shape, and the numbers in them match the settings."""

from pathlib import Path

import pytest
from app.core.config import Settings

KB = Path(__file__).resolve().parents[1] / "app" / "kb"
PAGES = sorted(p for p in KB.glob("*/*.md"))
HEADINGS = ["## What it is", "## How to use it", "## Common problems"]


@pytest.mark.parametrize("page", PAGES, ids=lambda p: f"{p.parent.name}/{p.stem}")
def test_a_page_has_a_title_and_the_three_headings(page):
    lines = page.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("# ")
    assert [line for line in lines if line.startswith("## ")] == HEADINGS
    assert len(" ".join(lines).split()) < 400, "keep help pages short"


def test_the_limits_page_matches_the_settings():
    text = (KB / "using-droplet" / "limits.md").read_text(encoding="utf-8")

    def default(name):
        return Settings.model_fields[name].default

    for row in (
        f"| Steps in one workflow | {default('MAX_NODES_PER_WORKFLOW')} |",
        f"| Runs and AI answers, together | {default('DAILY_RUN_LIMIT')} a day |",
        f"| Length of one run | {default('RUN_TIME_LIMIT_SECONDS') // 60} minutes |",
        f"| Scheduled workflows switched on | {default('MAX_ACTIVE_SCHEDULES')} |",
        f"| Items in For each item | {default('MAX_LOOP_ITEMS')} |",
        f"| Runs kept for each workflow | the latest {default('KEEP_RUNS_PER_WORKFLOW')} |",
    ):
        assert row in text

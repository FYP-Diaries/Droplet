"""The engine's link to the AI Agent step (Module V).

The engine never talks to an AI provider itself. It hands the step's filled-in
form to an AgentRunner and checks the answer it gets back:

    agent_runner(instructions, answer_type, choices, answer_length) -> str

Fayzan's app/services/llm_service.py provides the real one (Groq first, then
Gemini Flash-Lite, D-28) as:

    run_agent(instructions: str, *, answer_type: str, choices: list[str],
              answer_length: str) -> str
        raises LLMError(category, message)

Until that file exists, an AI Agent step fails with a plain message instead
of crashing the run. Tests pass their own runner.

Each AI Agent call counts toward the daily allowance it shares with runs
(D-15); run_service passes the number of calls still allowed.
"""

import re
from typing import Protocol

from app.services.engine.actions import ActionFailed

ANSWER_TYPES = {"text", "yes_no", "number", "choice"}
MAX_INSTRUCTIONS_CHARS = 8_000
MAX_ANSWER_CHARS = 4_000


class AgentRunner(Protocol):
    def __call__(
        self, instructions: str, answer_type: str, choices: list[str], answer_length: str
    ) -> str: ...


def default_agent_runner() -> AgentRunner:
    try:
        from app.services.llm_service import run_agent  # Fayzan, Module V
    except ImportError:

        def not_ready(instructions, answer_type, choices, answer_length):
            raise ActionFailed("ai", "The AI Agent step isn't switched on yet.")

        return not_ready

    def run(instructions, answer_type, choices, answer_length):
        try:
            return run_agent(
                instructions,
                answer_type=answer_type,
                choices=choices,
                answer_length=answer_length,
            )
        except ActionFailed:
            raise
        except Exception as exc:  # LLMError or anything the provider throws
            category = getattr(exc, "category", "ai")
            message = getattr(exc, "message", None) or "The AI service didn't answer. Try again."
            raise ActionFailed(category, message) from exc

    return run


def _choices(config: dict) -> list[str]:
    raw = config.get("choices") or []
    if isinstance(raw, str):
        raw = raw.split("\n")
    return [str(c).strip() for c in raw if str(c).strip()]


def run_agent_step(config: dict, agent_runner: AgentRunner) -> dict:
    """Run one AI Agent step from its resolved form. Returns its outputs."""
    instructions = str(config.get("instructions") or "").strip()
    if not instructions:
        raise ActionFailed("invalid_input", "Tell the agent what to do.")
    if len(instructions) > MAX_INSTRUCTIONS_CHARS:
        instructions = instructions[:MAX_INSTRUCTIONS_CHARS]
    answer_type = config.get("answer_type") or "text"
    if answer_type not in ANSWER_TYPES:
        raise ActionFailed("invalid_input", "Pick an answer type for the agent.")
    choices = _choices(config)
    if answer_type == "choice" and len(choices) < 2:
        raise ActionFailed("invalid_input", "Give the agent at least two options to choose from.")
    length = config.get("answer_length") or "short"

    raw = agent_runner(instructions, answer_type, choices, length)
    answer = normalise_answer(str(raw or ""), answer_type, choices)
    return {"answer": answer}


def normalise_answer(raw: str, answer_type: str, choices: list[str]) -> str:
    """Turn the model's reply into the exact form the step promised, so an
    If / Else after it can compare it safely."""
    text = raw.strip()
    if not text:
        raise ActionFailed("ai", "The AI gave an empty answer. Try again.")
    if answer_type == "yes_no":
        first = re.sub(r"[^a-z]", "", text.lower().split()[0]) if text.split() else ""
        if first in ("yes", "y", "true"):
            return "yes"
        if first in ("no", "n", "false"):
            return "no"
        raise ActionFailed("ai", "The AI didn't answer yes or no. Try again.")
    if answer_type == "number":
        match = re.search(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
        if not match:
            raise ActionFailed("ai", "The AI didn't answer with a number. Try again.")
        return match.group(0)
    if answer_type == "choice":
        lowered = text.lower()
        exact = [c for c in choices if c.lower() == lowered]
        if exact:
            return exact[0]
        # The longest option named in the reply, so "High" isn't matched inside "Highest".
        named = sorted((c for c in choices if c.lower() in lowered), key=len, reverse=True)
        if named:
            return named[0]
        raise ActionFailed("ai", "The AI's answer wasn't one of the options. Try again.")
    return text[:MAX_ANSWER_CHARS]

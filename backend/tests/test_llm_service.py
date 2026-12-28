"""The AI Agent step's model calls (run_agent). Groq and Gemini are faked."""

import json

import httpx
import pytest

from app.services import ai_client
from app.services.llm_service import LLMError, run_agent
from tests.fake_apps import install


@pytest.fixture
def apps_world(monkeypatch):
    return install(monkeypatch)

GROQ = ("POST", "api.groq.com/openai/v1/chat/completions")
GEMINI = ("POST", "generativelanguage.googleapis.com/v1beta/openai/chat/completions")


def reply(answer):
    return (200, {"choices": [{"message": {"content": json.dumps({"answer": answer})}}]})


@pytest.fixture
def models(apps_world, monkeypatch):
    monkeypatch.setattr(ai_client.ai_settings, "GROQ_API_KEY", "gsk-test")
    monkeypatch.setattr(ai_client.ai_settings, "GEMINI_API_KEY", "gem-test")
    return apps_world.web


def test_text_answer_asks_groq_with_a_schema(models):
    models.routes[GROQ] = reply("Ali asked for a refund.")
    assert run_agent("Summarise: Ali wants his money back.", answer_type="text") == "Ali asked for a refund."
    sent = json.loads(models[0].content)
    assert sent["model"] == "openai/gpt-oss-20b"
    assert sent["response_format"]["json_schema"]["schema"]["properties"]["answer"] == {"type": "string"}
    assert models[0].headers["Authorization"] == "Bearer gsk-test"
    assert "under 40 words" in sent["messages"][1]["content"]


def test_yes_no_and_number_and_choice(models):
    models.routes[GROQ] = reply("yes")
    assert run_agent("Is it urgent?", answer_type="yes_no") == "yes"
    models.routes[GROQ] = reply(42.0)
    assert run_agent("How many?", answer_type="number") == "42"
    models.routes[GROQ] = reply("Billing")
    assert run_agent("Which team?", answer_type="choice", choices=["Billing", "Support"]) == "Billing"
    enum = json.loads(models[-1].content)["response_format"]["json_schema"]["schema"]["properties"]["answer"]["enum"]
    assert enum == ["Billing", "Support"]


def test_a_wrong_shape_is_asked_again_once(models):
    answers = iter([reply("maybe"), reply("no")])
    def answer(request):
        status, body = next(answers)
        return httpx.Response(status, json=body)

    models.routes[GROQ] = answer
    assert run_agent("Is it urgent?", answer_type="yes_no") == "no"
    assert len(models) == 2
    assert "didn't match" in json.loads(models[1].content)["messages"][-1]["content"]


def test_gemini_answers_when_groq_is_busy(models):
    models.routes[GROQ] = (429, {})
    models.routes[GEMINI] = reply("From Gemini")
    assert run_agent("Say hi") == "From Gemini"
    assert json.loads(models[-1].content)["model"] == "gemini-2.5-flash-lite"


def test_both_down_is_an_error_with_the_last_category(models):
    models.routes[GROQ] = (429, {})
    models.routes[GEMINI] = (500, {})
    with pytest.raises(LLMError) as err:
        run_agent("Say hi")
    assert err.value.category == "ai"


def test_no_key_says_the_agent_is_not_set_up(apps_world, monkeypatch):
    monkeypatch.setattr(ai_client.ai_settings, "GROQ_API_KEY", "")
    monkeypatch.setattr(ai_client.ai_settings, "GEMINI_API_KEY", "")
    with pytest.raises(LLMError, match="isn't set up"):
        run_agent("Say hi")
    assert apps_world.web == []


@pytest.mark.parametrize("kwargs", [{"instructions": "  "}, {"instructions": "Pick", "answer_type": "choice", "choices": ["only one"]}])
def test_bad_settings_are_refused_before_calling(models, kwargs):
    instructions = kwargs.pop("instructions")
    with pytest.raises(LLMError) as err:
        run_agent(instructions, **kwargs)
    assert err.value.category == "invalid_input"
    assert models == []


def test_fenced_json_is_still_read():
    assert ai_client.parse_json('```json\n{"answer": "ok"}\n```') == {"answer": "ok"}
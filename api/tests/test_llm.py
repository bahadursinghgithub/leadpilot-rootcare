from types import SimpleNamespace

import pytest

from app.config import Settings
from app.llm import (AgentInput, ClaudeProvider, LLMError, LLMRouter, MockProvider, OpenAICompatProvider,
                     extract_facts, normalise)


def inp(text, facts=None):
    return AgentInput(text=text, facts=facts or {}, history=[], knowledge=[])


def test_extract_facts_english():
    f = extract_facts("Front hairline for 6 months, my father is bald", None)
    assert f["area"] == "front hairline" and f["duration_months"] == 6 and f["family_history"] == "yes"


def test_extract_facts_hinglish():
    f = extract_facts("Aage se baal ja rahe hain 1 saal se, papa ko bhi hai", None)
    assert f["area"] == "front hairline" and f["duration_months"] == 12 and f["family_history"] == "yes"


def test_short_answer_fills_pending_question():
    assert extract_facts("nothing", "tried") == {"tried": "nothing"}
    assert extract_facts("yes my dad", "family_history")["family_history"] == "yes"


def test_normalise_fixes_types():
    out = normalise({"reply": " hi ", "intent": "weird", "confidence": "2", "facts": {"budget_inr": 1500.0, "area": ""}})
    assert out["reply"] == "hi" and out["intent"] == "other" and out["confidence"] == 1.0
    assert out["facts"] == {"budget_inr": 1500}


def test_mock_asks_next_intake_question():
    res = MockProvider().generate(inp("crown area", {}))
    assert res.data["facts"]["area"] == "crown" and "How long" in res.data["reply"]


class FakeAnthropic:
    def __init__(self):
        self.kwargs = None
        self.messages = self

    def create(self, **kwargs):
        self.kwargs = kwargs
        block = SimpleNamespace(type="tool_use", input={"reply": "Hello", "intent": "intake", "facts": {"area": "crown"},
                                                        "is_medical": False, "confidence": 0.9, "handoff": False})
        return SimpleNamespace(content=[block], stop_reason="tool_use",
                               usage=SimpleNamespace(input_tokens=1_000_000, output_tokens=1_000_000))


def test_claude_forces_respond_tool_and_counts_cost():
    fake = FakeAnthropic()
    p = ClaudeProvider(Settings(_env_file=None, claude_model="claude-haiku-5-5"), client=fake)
    res = p.generate(inp("crown"))
    assert fake.kwargs["tool_choice"] == {"type": "tool", "name": "respond"}
    assert fake.kwargs["tools"][0]["name"] == "respond"
    assert res.data["facts"] == {"area": "crown"} and res.cost_usd == pytest.approx(0.60)


def test_claude_uses_auto_tool_choice_on_models_without_forced_tools():
    fake = FakeAnthropic()
    ClaudeProvider(Settings(_env_file=None, claude_model="claude-sonnet-5-5"), client=fake).generate(inp("x"))
    assert fake.kwargs["tool_choice"] == {"type": "auto"} and "thinking" not in fake.kwargs


def test_claude_without_key_raises():
    with pytest.raises(LLMError):
        ClaudeProvider(Settings(_env_file=None, anthropic_api_key=""))


def test_openai_compat_parses_tool_call():
    call = SimpleNamespace(function=SimpleNamespace(arguments='{"reply":"Hi","intent":"question","facts":{},'
                                                              '"is_medical":false,"confidence":0.8,"handoff":false}'))
    resp = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(tool_calls=[call]))],
                           usage=SimpleNamespace(prompt_tokens=10, completion_tokens=5))
    fake = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=lambda **k: resp)))
    res = OpenAICompatProvider("groq", Settings(_env_file=None), client=fake).generate(inp("hi"))
    assert res.data["reply"] == "Hi" and res.tokens_in == 10


class Broken:
    name, model = "broken", "x"

    def generate(self, _):
        raise RuntimeError("down")


def test_router_falls_back_and_records_error():
    res = LLMRouter(Broken(), MockProvider()).generate(inp("hello"))
    assert res.provider == "mock" and "broken" in res.errors[0]


def test_router_raises_when_all_fail():
    with pytest.raises(LLMError):
        LLMRouter(Broken(), None).generate(inp("hello"))

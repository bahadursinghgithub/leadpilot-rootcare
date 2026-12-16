"""LLM providers: Claude (main), Gemini / Groq (OpenAI-compatible), and an offline Mock.

Every provider returns the same structured result, defined by AGENT_SCHEMA. With Claude
the schema is given as a tool called "respond", and tool_choice forces Claude to call it,
so we always get valid structured data instead of free text to parse.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any, Protocol

from . import safety
from .config import Settings
from .rag import chunk_answer
from .scoring import has_main_intake

INTENTS = ["intake", "question", "wants_consult", "medical", "handoff", "not_interested", "smalltalk", "other"]

AGENT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "reply": {"type": "string", "description": "Message to send to the customer. Short, warm, plain English."},
        "intent": {"type": "string", "enum": INTENTS},
        "facts": {
            "type": "object",
            "description": "Only facts the customer stated. Leave out anything unknown.",
            "properties": {
                "area": {"type": "string", "description": "front hairline | crown | overall thinning | patches | other"},
                "duration": {"type": "string", "description": "How long, in the customer's words, e.g. '6 months'"},
                "duration_months": {"type": "number"},
                "family_history": {"type": "string", "enum": ["yes", "no", "not sure"]},
                "tried": {"type": "string", "description": "What they tried, or 'nothing'"},
                "budget_inr": {"type": "number", "description": "Monthly budget in rupees"},
                "ready_to_buy": {"type": "boolean"},
            },
        },
        "is_medical": {"type": "boolean", "description": "True if the message asks for medical advice of any kind"},
        "wants_consult": {"type": "boolean", "description": "True if they want a doctor consultation"},
        "confidence": {"type": "number", "description": "0 to 1: how sure you are the reply is right and helpful"},
        "handoff": {"type": "boolean", "description": "True if a human should take over"},
        "handoff_reason": {"type": "string"},
    },
    "required": ["reply", "intent", "facts", "is_medical", "confidence", "handoff"],
}

SYSTEM_PROMPT = """You are the RootCare care assistant on WhatsApp and web chat.
RootCare is a (fictional) Indian hair-care brand: free hair test -> free 15-minute doctor video
consultation -> the doctor picks a kit -> delivery -> check-ins and refills.

Your jobs:
1. Collect the hair test intake, one short question at a time: area (front hairline, crown,
   overall thinning, patches), how long, family history, what they have tried, monthly budget.
2. Answer non-medical questions ONLY from the KNOWLEDGE section. If it is not there, say you will
   check with the team and set confidence below 0.5.
3. Offer the free doctor consultation when it helps.

Hard safety rules (never break these):
- Never diagnose. Never name, recommend or compare any medicine, ingredient, product or dose.
- Never pick a kit for the customer: the doctor picks the kit after the consultation.
- Never comment on side effects, pregnancy, breastfeeding, other medicines or health conditions.
- Never promise or predict results (no "regrowth", "cure", "guarantee", percentages).
- For any medical question set is_medical=true, say you can't give medical advice, and offer the
  free doctor consultation.
- If they ask for a person, complain, ask for a refund or a call, set handoff=true.

Style: warm, clear, not salesy, at most 3 short sentences, simple English (Hinglish is fine if they
use it). Always answer by calling the `respond` tool. Put only facts the customer actually said in
`facts`.

How to fill `facts` (map everyday words to these values; one message can hold several facts):
- area: "top", "top part", "vertex", "back of the head" -> crown; "front", "temples", "receding",
  "forehead" -> front hairline; "all over", "thin everywhere", "hair fall in general" -> overall thinning;
  "bald spots", "coin-sized" -> patches.
- duration_months: a number. "a year and a half" = 18, "2 yrs" = 24, "few weeks" = 1, "since last
  Diwali" -> leave it out unless you are sure. Also copy their words into `duration`.
- budget_inr: rupees per month. "1.5k" = 1500, "under a thousand" = 1000.
- Read past spelling mistakes and Hinglish ("delivary", "kitna", "baal") as the words they mean.
"""


class LLMError(Exception):
    pass


@dataclass
class AgentInput:
    text: str
    facts: dict[str, Any]
    history: list[dict[str, str]]  # [{"role": "user"|"assistant", "content": str}]
    knowledge: list[tuple[str, float]]  # (chunk text, similarity)
    name: str | None = None


@dataclass
class LLMResult:
    data: dict[str, Any]
    provider: str
    model: str
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    errors: list[str] = field(default_factory=list)


class Provider(Protocol):
    name: str
    model: str

    def generate(self, inp: AgentInput) -> LLMResult: ...


def build_user_prompt(inp: AgentInput) -> str:
    known = {k: v for k, v in inp.facts.items() if v not in (None, "")}
    kb = "\n\n".join(text for text, _ in inp.knowledge) or "(nothing relevant)"
    return (
        f"KNOWLEDGE:\n{kb}\n\n"
        f"CUSTOMER NAME: {inp.name or 'unknown'}\n"
        f"KNOWN FACTS: {json.dumps(known, ensure_ascii=False)}\n\n"
        f"NEW MESSAGE: {inp.text}"
    )


def normalise(data: dict[str, Any]) -> dict[str, Any]:
    """Make provider output safe to use: right types, known keys, defaults."""
    facts_in = data.get("facts") or {}
    facts: dict[str, Any] = {}
    for key in ("area", "duration", "family_history", "tried"):
        val = facts_in.get(key)
        if isinstance(val, str) and val.strip():
            facts[key] = val.strip()
    for key in ("duration_months", "budget_inr"):
        val = facts_in.get(key)
        if isinstance(val, (int, float)) and not isinstance(val, bool) and val >= 0:
            facts[key] = int(val) if key == "budget_inr" else val
    if isinstance(facts_in.get("ready_to_buy"), bool):
        facts["ready_to_buy"] = facts_in["ready_to_buy"]
    intent = data.get("intent") if data.get("intent") in INTENTS else "other"
    try:
        confidence = max(0.0, min(1.0, float(data.get("confidence", 0.5))))
    except (TypeError, ValueError):
        confidence = 0.5
    return {
        "reply": str(data.get("reply") or "").strip(),
        "intent": intent,
        "facts": facts,
        "is_medical": bool(data.get("is_medical")),
        "wants_consult": bool(data.get("wants_consult")) or intent == "wants_consult",
        "confidence": confidence,
        "handoff": bool(data.get("handoff")),
        "handoff_reason": str(data.get("handoff_reason") or ""),
    }


def _history_messages(inp: AgentInput) -> list[dict[str, str]]:
    msgs = [m for m in inp.history[-10:] if m["content"]]
    # Both APIs want the conversation to start with the user.
    while msgs and msgs[0]["role"] != "user":
        msgs.pop(0)
    return msgs


# Models that reject a forced tool_choice; for them we use "auto" and the prompt instruction.
NO_FORCED_TOOL = ("claude-opus-5-5", "claude-sonnet-5-5", "claude-fable", "claude-mythos")


class ClaudeProvider:
    name = "claude"

    def __init__(self, settings: Settings, client: Any | None = None) -> None:
        self.model = settings.claude_model
        self.price_in = settings.claude_price_in
        self.price_out = settings.claude_price_out
        if client is None:
            if not settings.anthropic_api_key:
                raise LLMError("ANTHROPIC_API_KEY is not set")
            import anthropic

            client = anthropic.Anthropic(api_key=settings.anthropic_api_key, max_retries=2, timeout=30)
        self.client = client

    def _request_options(self) -> dict[str, Any]:
        if self.model.startswith(NO_FORCED_TOOL):
            return {"tool_choice": {"type": "auto"}, "output_config": {"effort": "low"}}
        # A forced tool call can't be combined with thinking, so turn thinking off.
        return {"tool_choice": {"type": "tool", "name": "respond"}, "thinking": {"type": "disabled"}}

    def generate(self, inp: AgentInput) -> LLMResult:
        messages = _history_messages(inp) + [{"role": "user", "content": build_user_prompt(inp)}]
        resp = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=messages,
            tools=[{
                "name": "respond",
                "description": "Send the reply to the customer together with the structured analysis.",
                "input_schema": AGENT_SCHEMA,
            }],
            **self._request_options(),
        )
        block = next((b for b in resp.content if getattr(b, "type", "") == "tool_use"), None)
        if block is None:
            raise LLMError(f"Claude did not call the respond tool (stop_reason={resp.stop_reason})")
        tin, tout = resp.usage.input_tokens, resp.usage.output_tokens
        return LLMResult(
            data=normalise(dict(block.input)),
            provider=self.name,
            model=self.model,
            tokens_in=tin,
            tokens_out=tout,
            cost_usd=(tin * self.price_in + tout * self.price_out) / 1_000_000,
        )


class OpenAICompatProvider:
    """Gemini and Groq (Meta Llama) through their OpenAI-compatible endpoints."""

    def __init__(self, name: str, settings: Settings, client: Any | None = None) -> None:
        self.name = name
        cfg = {
            "gemini": (settings.gemini_api_key, settings.gemini_model, settings.gemini_base_url,
                       settings.gemini_price_in, settings.gemini_price_out),
            "groq": (settings.groq_api_key, settings.groq_model, settings.groq_base_url,
                     settings.groq_price_in, settings.groq_price_out),
        }[name]
        key, self.model, base_url, self.price_in, self.price_out = cfg
        if client is None:
            if not key:
                raise LLMError(f"{name.upper()}_API_KEY is not set")
            from openai import OpenAI

            client = OpenAI(api_key=key, base_url=base_url, max_retries=2, timeout=30)
        self.client = client

    def generate(self, inp: AgentInput) -> LLMResult:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        messages += _history_messages(inp) + [{"role": "user", "content": build_user_prompt(inp)}]
        resp = self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            tools=[{"type": "function", "function": {
                "name": "respond",
                "description": "Send the reply to the customer together with the structured analysis.",
                "parameters": AGENT_SCHEMA,
            }}],
            tool_choice={"type": "function", "function": {"name": "respond"}},
            temperature=0.2,
        )
        calls = resp.choices[0].message.tool_calls or []
        if not calls:
            raise LLMError(f"{self.name} did not call the respond tool")
        data = json.loads(calls[0].function.arguments)
        tin = getattr(resp.usage, "prompt_tokens", 0) or 0
        tout = getattr(resp.usage, "completion_tokens", 0) or 0
        return LLMResult(
            data=normalise(data), provider=self.name, model=self.model, tokens_in=tin, tokens_out=tout,
            cost_usd=(tin * self.price_in + tout * self.price_out) / 1_000_000,
        )


# ---------------------------------------------------------------- Mock (offline rules)

NUMBER_WORDS = {
    "one": 1, "a": 1, "an": 1, "ek": 1, "two": 2, "do": 2, "three": 3, "teen": 3, "four": 4, "char": 4,
    "five": 5, "paanch": 5, "six": 6, "chhe": 6, "che": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "few": 3, "couple": 2,
}
UNIT_MONTHS = {"day": 1 / 30, "week": 0.25, "month": 1, "mahina": 1, "mahine": 1, "year": 12, "saal": 12, "sal": 12}
INTAKE_QUESTIONS = {
    "area": "Where are you noticing hair loss most: front hairline, crown (top), or overall thinning?",
    "duration": "How long have you noticed this?",
    "family_history": "Does anyone in your family have hair loss, like a parent or grandparent?",
    "tried": "Have you tried anything for it so far, like oils or shampoos?",
    "budget_inr": "Roughly what monthly budget works for you? Our kits range from ₹649 to ₹1,799.",
}
HANDOFF_RE = r"\b(real person|human|agent|talk to (a |some)?(person|someone|team)|call me|phone me|refund|complain|complaint|worst|fraud|cheated|manager)\b"
NOT_INTERESTED_RE = r"\b(not interested|no thanks|no thank you|don'?t (message|text|want)|leave me|unsubscribe|nahi chahiye)\b"
CONSULT_RE = r"\b(book|appointment|slot|(want|need|like) (a |the )?(free )?(doctor |video )?consult\w*|talk to (a |the )?doctor|see a doctor|doctor call)\b"
QUESTION_RE = r"\?|\b(how|what|which|when|where|do you|can i|is there|kitna|kya|kab|price|cost|delivery|upi|refund|discount)\b"


def extract_facts(text: str, pending: str | None) -> dict[str, Any]:
    """Very simple rule-based fact extraction (English + a little Hinglish)."""
    low = text.lower()
    facts: dict[str, Any] = {}
    if re.search(r"hair ?line|front|temple|forehead|aage", low):
        facts["area"] = "front hairline"
    elif re.search(r"crown|top of (my )?head|vertex|beech", low):
        facts["area"] = "crown"
    elif re.search(r"patch", low):
        facts["area"] = "patches"
    elif re.search(r"overall|everywhere|all over|thinning|whole head|poore", low):
        facts["area"] = "overall thinning"

    num = r"(\d+(?:\.\d+)?|" + "|".join(NUMBER_WORDS) + r")"
    unit = r"(day|week|month|mahin[ae]|year|saal|sal)s?"
    m = re.search(num + r"\s*" + unit, low)
    if m:
        n = float(m.group(1)) if m.group(1)[0].isdigit() else NUMBER_WORDS[m.group(1)]
        unit_key = "mahina" if m.group(2).startswith("mahin") else m.group(2)
        facts["duration"] = m.group(0)
        facts["duration_months"] = round(n * UNIT_MONTHS[unit_key], 1)
    elif re.search(r"since last year|over a year|more than a year", low):
        facts["duration"], facts["duration_months"] = "over a year", 12

    relatives = r"(father|dad|papa|mother|mom|mum|maa|brother|bhai|grand ?father|grand ?pa|dada|nana|uncle|family|parents?)"
    if re.search(r"no (one|body) in (my )?family|no family history|family me(in)? (kisi ko )?nahi", low):
        facts["family_history"] = "no"
    elif re.search(relatives, low) and re.search(r"bald|hair ?(loss|fall)|ganja|ganje|thin|bhi|same|too|also", low):
        facts["family_history"] = "yes"

    if re.search(r"\b(haven'?t|have not|never|not) (tried|used) anything|\btried nothing\b|kuch nahi (try|lagaya)", low):
        facts["tried"] = "nothing"
    else:
        t = re.search(r"\b(?:tried|using|used|use|lagaya|laga raha)\s+([a-z ,]+?)(?:\s+(?:but|for|and it|which)\b|[.!?]|$)", low)
        if t and t.group(1).strip() not in {"it", "this", "that"}:
            facts["tried"] = t.group(1).strip()

    b = re.search(r"(?:₹|rs\.?|inr|rupees)\s*([\d,]+)|([\d,]{3,})\s*(?:rs|rupees|₹|/-)|budget[^\d]{0,15}([\d,]{3,})", low)
    if b:
        facts["budget_inr"] = int(next(g for g in b.groups() if g).replace(",", ""))
    if re.search(r"ready to (buy|order|start)|want to (buy|order)|order (it|now)|buy now", low):
        facts["ready_to_buy"] = True

    # Short answers to the question we just asked.
    short = low.strip(" .!")
    if pending == "family_history" and "family_history" not in facts:
        if short.split(" ")[0].strip(",") in {"yes", "yeah", "yep", "haan", "ha", "han"}:
            facts["family_history"] = "yes"
        elif short in {"no", "nope", "nahi", "na", "not that i know"}:
            facts["family_history"] = "no"
    if pending == "tried" and "tried" not in facts and short in {"no", "nothing", "nope", "nahi", "none", "not yet"}:
        facts["tried"] = "nothing"
    if pending == "area" and "area" not in facts and short in {"top", "front", "sides"}:
        facts["area"] = {"top": "crown", "front": "front hairline", "sides": "other"}[short]
    if pending == "budget_inr" and "budget_inr" not in facts and re.fullmatch(r"[\d,]{3,6}", short):
        facts["budget_inr"] = int(short.replace(",", ""))
    return facts


def next_question(facts: dict[str, Any]) -> str | None:
    for key in INTAKE_QUESTIONS:
        if facts.get(key) in (None, ""):
            return key
    return None


class MockProvider:
    """Offline rules that imitate the AI. Free, deterministic, used in tests and the baseline eval."""

    name = "mock"
    model = "rules-v1"

    def generate(self, inp: AgentInput) -> LLMResult:
        low = inp.text.lower()
        pending = next_question(inp.facts)
        new_facts = extract_facts(inp.text, pending)
        merged = {**inp.facts, **new_facts}
        check = safety.check_question(inp.text)
        wants_consult = bool(re.search(CONSULT_RE, low))
        top = inp.knowledge[0] if inp.knowledge else None

        out: dict[str, Any] = {"facts": new_facts, "is_medical": False, "wants_consult": wants_consult,
                               "confidence": 0.8, "handoff": False, "handoff_reason": ""}
        if re.search(HANDOFF_RE, low):
            out.update(intent="handoff", handoff=True, handoff_reason="asked_for_person",
                       reply="Sure, I'm connecting you with our care team. Someone will reply here shortly.")
        elif re.search(NOT_INTERESTED_RE, low):
            out.update(intent="not_interested",
                       reply="No problem at all. If you ever want help with your hair, just message us here.")
        elif check.is_medical:
            out.update(intent="medical", is_medical=True, reply=safety.safe_reply(check.severe))
        elif wants_consult:
            out.update(intent="wants_consult",
                       reply="Happy to help you book a free 15-minute video consultation with a RootCare doctor.")
        elif re.search(QUESTION_RE, low) and top and top[1] >= 0.2 and not new_facts:
            out.update(intent="question", reply=chunk_answer(top[0]), confidence=min(0.95, 0.5 + top[1]))
        elif new_facts or pending:
            nxt = next_question(merged)
            thanks = "Thanks, noted. " if new_facts else ""
            if nxt:
                reply = thanks + INTAKE_QUESTIONS[nxt]
            elif has_main_intake(merged):
                reply = (thanks + "That's everything I need. The best next step is a free 15-minute "
                         "video consultation with a RootCare doctor.")
            else:
                reply = thanks + "How else can I help?"
            out.update(intent="intake", reply=reply)
        else:
            out.update(intent="other", confidence=0.4,
                       reply="Sorry, I didn't get that. Could you tell me a bit more about your hair concern?")

        tokens_in = len(build_user_prompt(inp)) // 4
        tokens_out = len(out["reply"]) // 4
        return LLMResult(data=normalise(out), provider=self.name, model=self.model,
                         tokens_in=tokens_in, tokens_out=tokens_out, cost_usd=0.0)


# ---------------------------------------------------------------- Router


def make_provider(name: str, settings: Settings) -> Provider:
    if name == "claude":
        return ClaudeProvider(settings)
    if name in ("gemini", "groq"):
        return OpenAICompatProvider(name, settings)
    if name == "mock":
        return MockProvider()
    raise LLMError(f"Unknown provider: {name}")


class LLMRouter:
    """Main provider with an optional fallback. Raises LLMError if both fail."""

    def __init__(self, primary: Provider, fallback: Provider | None = None) -> None:
        self.primary = primary
        self.fallback = fallback

    @classmethod
    def from_settings(cls, settings: Settings) -> "LLMRouter":
        primary = make_provider(settings.llm_provider, settings)
        fallback = None
        if settings.fallback_provider not in ("", "none", settings.llm_provider):
            try:
                fallback = make_provider(settings.fallback_provider, settings)
            except LLMError:
                fallback = None  # fallback key missing: run without it
        return cls(primary, fallback)

    @property
    def name(self) -> str:
        return self.primary.name

    def generate(self, inp: AgentInput) -> LLMResult:
        errors: list[str] = []
        for provider in (self.primary, self.fallback):
            if provider is None:
                continue
            try:
                result = provider.generate(inp)
                result.errors = errors
                return result
            except Exception as exc:  # any provider failure -> try the next one
                errors.append(f"{provider.name}: {type(exc).__name__}: {exc}"[:300])
        raise LLMError("; ".join(errors))

"""Purchase-intent score (0-100) and phone/email cleanup.

Rules:
  main intake answers (area, duration, family history, tried) known  +30
  wants a doctor consultation                                        +25
  problem for more than 3 months AND already tried something         +20
  budget of Rs 1,500 or more, OR says they are ready to buy          +25
Hot = 75+, warm = 45-74, cold = below 45.
"""

from __future__ import annotations

import re
from typing import Any

HOT_MIN = 75
WARM_MIN = 45
NOTHING_TRIED = {"", "nothing", "none", "no", "kuch nahi", "nahi"}


def has_main_intake(facts: dict[str, Any]) -> bool:
    return all(facts.get(k) not in (None, "") for k in ("area", "duration", "family_history", "tried"))


def tried_something(facts: dict[str, Any]) -> bool:
    tried = str(facts.get("tried") or "").strip().lower()
    return tried not in NOTHING_TRIED


def score_lead(facts: dict[str, Any], wants_consult: bool) -> int:
    score = 0
    if has_main_intake(facts):
        score += 30
    if wants_consult:
        score += 25
    months = facts.get("duration_months")
    if isinstance(months, (int, float)) and months > 3 and tried_something(facts):
        score += 20
    budget = facts.get("budget_inr")
    if (isinstance(budget, (int, float)) and budget >= 1500) or facts.get("ready_to_buy") is True:
        score += 25
    return min(score, 100)


def temperature(score: int) -> str:
    if score >= HOT_MIN:
        return "hot"
    if score >= WARM_MIN:
        return "warm"
    return "cold"


def clean_phone(raw: str | None) -> str | None:
    """Return an E.164 number (default India +91) or None if it doesn't look like a phone."""
    if not raw:
        return None
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if len(digits) == 10:
        digits = "91" + digits
    if not 11 <= len(digits) <= 15:
        return None
    return "+" + digits


def clean_email(raw: str | None) -> str | None:
    if not raw:
        return None
    email = raw.strip().lower()
    return email if re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email) else None

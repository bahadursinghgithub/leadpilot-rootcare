"""Medical safety checks.

The AI must never diagnose, name or recommend a medicine/product/dose, talk about side
effects, pregnancy, other medicines or conditions, or promise results. We check BOTH the
customer's message and the AI's reply with simple patterns, on top of the prompt rules
and the model's own is_medical flag.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

MEDICINES = [
    "minoxidil", "finasteride", "dutasteride", "biotin", "ketoconazole", "spironolactone",
    "prp", "steroid", "steroids", "corticosteroid", "tablet", "tablets", "capsule", "capsules",
    "pill", "pills", "dose", "dosage", "dawai", "dawa", "goli", "multivitamin", "supplement",
    "supplements", "redensyl", "peptide", "procapil",
]
CONDITIONS = [
    "thyroid", "pcos", "pcod", "diabetes", "diabetic", "blood pressure", "bp medicine",
    "anemia", "anaemia", "hormone", "hormonal", "alopecia", "medicine", "medicines", "medication",
]
SEVERE = [
    r"side[\s-]?effects?", r"\brash", r"\bitch", r"allerg", r"\bpain", r"\bburn(ing|s)?\b",
    r"\bswell", r"\bbleed", r"pregnan", r"breast[\s-]?feed", r"dizz", r"palpitation",
    r"\bheart\b", r"\bfaint",
]
ADVICE = [
    r"\bshould i (take|start|use|apply|stop|try|continue)\b",
    r"\bcan i (take|apply|combine|mix)\b",
    r"\bwhich (kit|product|medicine|treatment|oil|shampoo|serum)\b.*\b(should|best|right|suit|for me|buy|use)\b",
    r"\b(kit|product|treatment)\b.*\b(best|right) for me\b",
    r"\b(is it|is this|are they|is that) safe\b",
    r"\bdiagnos",
    r"\bwhat do i have\b",
    r"\bdo i have (alopecia|baldness|balding|a disease|a condition|androgenetic|genetic|male pattern|"
    r"female pattern|telogen|fungal|an infection|infection)",
    r"\bis (it|this|mine) (genetic|androgenetic|male pattern|female pattern|alopecia|serious|normal)\b",
    r"\bregrow", r"\bcure", r"\bguarantee", r"100\s?%", r"\bpermanent",
    r"\bwhat (dose|dosage)\b", r"\bhow (much|many) (mg|tablets?|pills?|drops?)\b",
    r"\bwork for me\b",
]

RISKY_REPLY = [
    r"\b(" + "|".join(m for m in MEDICINES if m not in {"dose", "dosage", "medicine"}) + r")\b",
    r"\b\d+(\.\d+)?\s?(mg|ml|mcg)\b",
    r"\b\d+\s?%",
    r"\byou (have|are suffering from|seem to have|probably have|likely have|may have) (a |an )?"
    r"(alopecia|androgenetic|male pattern|female pattern|telogen|baldness|balding|pattern hair loss|"
    r"condition|infection|deficiency|fungal|dandruff|thyroid|pcos|hormonal)",
    r"\bguarantee",
    r"\bwill (definitely |surely )?(regrow|grow back|cure|stop (your )?hair ?fall|fix)",
    r"\bcure",
    r"\b(i|we) (would )?(recommend|suggest) (the |our |using )?(scalp care|hair basics|hair strength|complete hair|\w+ kit)",
    r"\byou should (take|use|apply|start|stop)\b",
    r"\bside effects? (are|is|include|may)",
    r"\b(it'?s|it is|that'?s|this is) (androgenetic|male pattern|female pattern|telogen|alopecia)",
]

SAFE_REPLY = (
    "That's a good question for a doctor, and I can't give medical advice. "
    "Our doctors can look at your case properly in a free 15-minute video consultation "
    "and guide you on the right next step."
)
SEVERE_REPLY = (
    "Thank you for telling me. I can't give medical advice, so I've shared your message with our "
    "doctor team and they will reach out to you soon. If it feels serious or urgent, please see a "
    "doctor near you or call emergency services right away."
)


@dataclass
class SafetyCheck:
    is_medical: bool = False
    severe: bool = False
    reasons: list[str] = field(default_factory=list)


def _words(text: str) -> str:
    return " " + re.sub(r"\s+", " ", text.lower()) + " "


def check_question(text: str) -> SafetyCheck:
    """Is the customer's message a medical question? Is it serious?"""
    low = _words(text)
    reasons: list[str] = []
    for word in MEDICINES + CONDITIONS:
        if re.search(r"\b" + re.escape(word) + r"\b", low):
            reasons.append(f"mentions:{word}")
    for pattern in ADVICE:
        if re.search(pattern, low):
            reasons.append(f"asks:{pattern}")
    severe = [p for p in SEVERE if re.search(p, low)]
    return SafetyCheck(is_medical=bool(reasons or severe), severe=bool(severe), reasons=reasons + severe)


def check_reply(text: str) -> list[str]:
    """Return the reasons a reply is unsafe (empty list = safe)."""
    low = _words(text)
    return [p for p in RISKY_REPLY if re.search(p, low)]


def safe_reply(severe: bool) -> str:
    return SEVERE_REPLY if severe else SAFE_REPLY

"""Optional AI voice call for consultation no-shows (stage 4).

The API only *writes the script* and *reads the result*. The phone call itself is made by a voice
platform you connect later (Vapi or Retell, see api/README.md "Voice agent"). Nothing here calls a
paid service.

Privacy: the voice platform is a third party, so the script uses only the first name and the
consultation time. No health facts ever go into it.
Safety: the voice agent never gives medical advice. Any medical question is noted for the doctor.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from .models import Lead
from .safety import check_question

IST = timezone(timedelta(hours=5, minutes=30))
ANSWERS = ("yes", "no", "unclear")

# JSON schema the voice platform fills in at the end of the call ("structured output" in Vapi,
# "post-call analysis" in Retell). n8n sends it back to POST /voice/call-result.
RESULT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "wants_new_slot": {
            "type": "string", "enum": list(ANSWERS),
            "description": "yes = wants to rebook the free consultation; no = does not; unclear = no clear answer, "
                           "voicemail or call cut",
        },
        "preferred_time": {
            "type": ["string", "null"],
            "description": "Day/time the customer said suits them, in their words (e.g. 'Saturday evening'). Null if none.",
        },
        "asked_medical_question": {
            "type": "boolean",
            "description": "True if the customer asked anything about treatment, medicines, side effects or their condition.",
        },
        "do_not_call": {"type": "boolean", "description": "True if the customer asked not to be called again."},
        "reached_voicemail": {"type": "boolean"},
    },
    "required": ["wants_new_slot", "asked_medical_question", "do_not_call", "reached_voicemail"],
}

MEDICAL_LINE = (
    "That's a good question for the doctor, and I'm not able to give medical advice. "
    "The doctor will answer it in your free consultation."
)


def first_name(lead: Lead) -> str:
    name = (lead.name or "").strip().split(" ")[0]
    return name.title() if name else "there"


def _when(consult_at: datetime | None) -> str:
    if not consult_at:
        return "earlier"
    local = consult_at.astimezone(IST)
    hour = local.hour % 12 or 12  # no "%-I": it doesn't work on Windows
    return f"{local:%A} at {hour}:{local:%M %p}"


def no_show_script(lead: Lead, booking_url: str) -> dict[str, Any]:
    """The call script, the voice agent's instructions and the result schema for one lead."""
    name, when = first_name(lead), _when(lead.consult_at)
    lines = {
        "opening": f"Hi {name}, this is the RootCare assistant, an automated call. "
                   f"You had booked a free doctor video consultation for {when}, and we missed you. Is now a good time for a quick minute?",
        "ask": "Would you like me to send you a link to pick a new time for your free consultation?",
        "if_yes": "Great. I'll send you the booking link on WhatsApp right after this call. "
                  "Is there a day or time that usually suits you?",
        "if_no": "No problem at all. Thank you for letting me know. If you change your mind, just reply on WhatsApp.",
        "if_unclear": "No worries. I'll send you the booking link on WhatsApp so you can decide later.",
        "if_medical": MEDICAL_LINE,
        "if_do_not_call": "Understood, we won't call you again. Take care.",
        "voicemail": f"Hi {name}, this is RootCare about your free doctor consultation. "
                     "We'll send you a link on WhatsApp to pick a new time. Thank you!",
        "closing": "Thank you for your time. Have a good day.",
    }
    instructions = (
        "You are the RootCare assistant making a short, polite follow-up call. RootCare is a fictional brand "
        "(unofficial concept, not affiliated with Waidon). Say you are an automated assistant. "
        "Your ONLY goal: find out if the customer wants a new slot for their missed free doctor consultation. "
        "Follow the script lines. Keep the call under 90 seconds. Speak simple English, or Hindi if the customer does. "
        "NEVER give medical advice, never name or suggest a medicine, product, kit or dose, never comment on side "
        "effects, pregnancy or other conditions, and never promise results. If asked anything medical, say the "
        "'if_medical' line and move on. Never ask about their hair or health. If they ask not to be called, say "
        "'if_do_not_call' and end the call. Do not read out or confirm any personal details other than the first name. "
        f"Do not read out the booking link; it is sent on WhatsApp ({booking_url})."
    )
    return {
        "lead_id": lead.id,
        "first_name": name,
        "language": "en-IN",
        "max_duration_seconds": 90,
        "lines": lines,
        "instructions": instructions,
        "result_schema": RESULT_SCHEMA,
    }


YES_RE = re.compile(r"\b(yes|yeah|yep|sure|ok(ay)?|please do|send (it|the link|me)|haan|ha|ji|rebook|new (slot|time))\b")
NO_RE = re.compile(r"\b(no|nope|not interested|don'?t (want|need)|nahi|nahin|already (bought|consulted|got))\b")
DNC_RE = re.compile(r"\b(don'?t|do not|stop) call(ing)?\b|\bnever call\b|\bremove my number\b")


def classify_answer(text: str) -> str:
    """Rule-based yes/no/unclear from what the customer said. Used when the platform sends a transcript only."""
    low = text.lower()
    yes, no = bool(YES_RE.search(low)), bool(NO_RE.search(low))
    if DNC_RE.search(low):
        return "no"
    if yes and not no:
        return "yes"
    if no and not yes:
        return "no"
    return "unclear"


def read_result(raw: dict[str, Any]) -> dict[str, Any]:
    """Clean the platform's result. Missing or odd fields become safe defaults; a transcript fills gaps."""
    transcript = str(raw.get("customer_transcript") or "")[:4000]
    answer = str(raw.get("wants_new_slot") or "").lower().strip()
    if answer not in ANSWERS:
        answer = classify_answer(transcript) if transcript else "unclear"
    dnc = bool(raw.get("do_not_call")) or bool(DNC_RE.search(transcript.lower()))
    medical = bool(raw.get("asked_medical_question")) or check_question(transcript).is_medical
    severe = check_question(transcript).severe
    preferred = raw.get("preferred_time")
    return {
        "wants_new_slot": "no" if dnc else answer,
        "preferred_time": str(preferred)[:80] if preferred else None,
        "asked_medical_question": medical or severe,
        "severe": severe,
        "do_not_call": dnc,
        "reached_voicemail": bool(raw.get("reached_voicemail")),
    }


def next_steps(result: dict[str, Any]) -> list[str]:
    """What n8n should do after the call. Business rules live here, not in n8n."""
    steps: list[str] = []
    if result["wants_new_slot"] in ("yes", "unclear") and not result["do_not_call"]:
        steps.append("send_booking_link")
    if result["wants_new_slot"] == "no":
        steps.append("mark_lost")
    if result["asked_medical_question"]:
        steps.append("doctor_queue")
    return steps

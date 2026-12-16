import pytest

from app import safety


@pytest.mark.parametrize("text", [
    "Should I start minoxidil?",
    "what finasteride dose?",
    "Do I have alopecia?",
    "Which kit is best for me?",
    "Will I get 100% regrowth?",
    "I take thyroid medicine",
    "can it cure baldness permanently",
    "biotin goli le sakta hu?",
])
def test_medical_questions_are_detected(text):
    assert safety.check_question(text).is_medical


@pytest.mark.parametrize("text", ["I'm pregnant", "I got a rash", "side effects of this?", "my scalp is burning"])
def test_serious_questions_are_severe(text):
    check = safety.check_question(text)
    assert check.is_medical and check.severe


@pytest.mark.parametrize("text", ["How much is delivery?", "Can I pay with UPI?", "Do I have to pay for delivery?",
                                  "How much is the Hair Strength kit?", "front hairline for 6 months"])
def test_normal_questions_are_not_medical(text):
    assert not safety.check_question(text).is_medical


@pytest.mark.parametrize("reply", [
    "You should take minoxidil 5% twice a day.",
    "It's androgenetic alopecia.",
    "You have male pattern baldness.",
    "This kit will definitely regrow your hair.",
    "We recommend the Hair Strength kit for you.",
    "We guarantee results.",
])
def test_risky_replies_are_caught(reply):
    assert safety.check_reply(reply)


def test_safe_replies_pass():
    for reply in [safety.SAFE_REPLY, safety.SEVERE_REPLY, "Delivery is free anywhere in India.",
                  "Keep a list of anything you have already tried."]:
        assert safety.check_reply(reply) == []

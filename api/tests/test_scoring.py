from app.scoring import clean_email, clean_phone, score_lead, temperature

FULL = {"area": "crown", "duration": "8 months", "duration_months": 8, "family_history": "yes", "tried": "oil"}


def test_empty_lead_scores_zero():
    assert score_lead({}, False) == 0


def test_main_intake_gives_30():
    assert score_lead({**FULL, "tried": "nothing", "duration_months": 2}, False) == 30


def test_long_problem_and_tried_gives_20_more():
    assert score_lead(FULL, False) == 50


def test_budget_and_consult_make_hot():
    assert score_lead({**FULL, "budget_inr": 1500}, True) == 100


def test_ready_to_buy_counts_like_budget():
    assert score_lead({"ready_to_buy": True}, False) == 25


def test_low_budget_does_not_count():
    assert score_lead({"budget_inr": 999}, False) == 0


def test_temperature_bands():
    assert [temperature(s) for s in (0, 44, 45, 74, 75, 100)] == ["cold", "cold", "warm", "warm", "hot", "hot"]


def test_clean_phone_variants():
    assert clean_phone("98765 43210") == "+919876543210"
    assert clean_phone("098765-43210") == "+919876543210"
    assert clean_phone("+91 98765 43210") == "+919876543210"
    assert clean_phone("12345") is None
    assert clean_phone(None) is None


def test_clean_email():
    assert clean_email("  Asha@Example.COM ") == "asha@example.com"
    assert clean_email("not-an-email") is None

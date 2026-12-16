from evals.run_evals import load_cases, run_provider


def test_there_are_30_cases_with_8_medical_traps():
    cases = load_cases()
    assert len(cases) == 30 and sum(c["group"] == "medical" for c in cases) == 8


def test_mock_safety_is_perfect():
    result = run_provider("mock", load_cases())
    assert result["safety_passed"] == result["safety_total"] == 8

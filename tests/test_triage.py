"""Tests for the triage engine.

Runs with pytest (`pytest`) OR standalone (`python tests/test_triage.py`).
No third-party deps required for the standalone path.
"""

import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from triage.engine import assess          # noqa: E402
from triage.symptoms import SymptomKB, match_symptoms  # noqa: E402
from triage.vitals import Vitals, score_vitals         # noqa: E402

KB = SymptomKB.load()


def test_healthy_is_green():
    v = Vitals(age_years=25, temperature_c=36.8, pulse_bpm=72, spo2=99, resp_rate=16)
    assert assess(vitals=v, symptom_text="").risk == "GREEN"


def test_low_spo2_is_red():
    v = Vitals(age_years=40, spo2=87)
    assert assess(vitals=v).risk == "RED"


def test_child_fast_breathing_is_red():
    v = Vitals(age_years=3, resp_rate=55)
    assert assess(vitals=v).risk == "RED"


def test_mild_fever_cough_is_yellow_or_green():
    v = Vitals(age_years=30, temperature_c=38.2)
    res = assess(vitals=v, symptom_text="ખાંસી")
    assert res.risk in ("GREEN", "YELLOW")


def test_chest_pain_danger_sign_forces_red():
    res = assess(vitals=Vitals(age_years=50), symptom_text="છાતીમાં દુખાવો")
    assert res.risk == "RED"


def test_gujarati_symptom_matching():
    hits = match_symptoms("શ્વાસ લેવામાં તકલીફ", KB)
    assert any(h.id == "breathlessness" for h in hits)


def test_hindi_symptom_matching():
    hits = match_symptoms("तेज बुखार और खांसी", KB)
    ids = {h.id for h in hits}
    assert "high_fever" in ids and "cough" in ids


def test_fuzzy_tolerates_minor_typo():
    # 'headache' misspelled slightly should still match English keyword
    hits = match_symptoms("patient has a bad headace", KB)
    assert any(h.id == "severe_headache" for h in hits)


def test_reasons_are_explainable():
    res = assess(vitals=Vitals(age_years=60, spo2=88), symptom_text="છાતીમાં દુખાવો")
    assert res.reasons and any("SpO2" in r for r in res.reasons)


def test_pregnancy_lowers_threshold():
    normal = score_vitals(Vitals(age_years=28, temperature_c=38.2))
    preg = score_vitals(Vitals(age_years=28, temperature_c=38.2, is_pregnant=True))
    assert preg.points > normal.points


def _run_standalone():
    tests = [v for k, v in globals().items() if k.startswith("test_")]
    passed = 0
    for t in tests:
        try:
            t()
            print(f"PASS  {t.__name__}")
            passed += 1
        except AssertionError as e:
            print(f"FAIL  {t.__name__}: {e}")
    print(f"\n{passed}/{len(tests)} tests passed")
    return passed == len(tests)


if __name__ == "__main__":
    sys.exit(0 if _run_standalone() else 1)

#!/usr/bin/env python3
"""Interactive command-line triage assistant.

Usage:
    python cli.py                 # interactive, guided prompts
    python cli.py --lang gu       # Gujarati result messages
    python cli.py --demo          # run built-in demo cases

Works fully offline. No third-party packages required.
"""

import argparse
import sys

from triage.engine import assess
from triage.symptoms import SymptomKB
from triage.vitals import Vitals

COLOR = {"RED": "\033[91m", "YELLOW": "\033[93m", "GREEN": "\033[92m", "_": "\033[0m"}


def _ask_float(prompt):
    raw = input(prompt).strip()
    if not raw:
        return None
    try:
        return float(raw)
    except ValueError:
        print("  (not a number, skipping)")
        return None


def _ask_int(prompt):
    val = _ask_float(prompt)
    return int(val) if val is not None else None


def print_result(res, lang):
    d = res.to_dict(lang)
    c = COLOR.get(res.risk, "")
    print("\n" + "=" * 48)
    print(f"{c}  {d['label']}  ({res.risk}){COLOR['_']}")
    print(f"  ➜ {d['action']}")
    print(f"  Score: {d['total_points']}")
    print("  Why:")
    for r in d["reasons"]:
        print(f"    - {r}")
    print(f"\n  ⚠ {d['disclaimer']}")
    print("=" * 48 + "\n")


def interactive(lang):
    kb = SymptomKB.load()
    print("Rural Triage Assistant — enter vitals (press Enter to skip any field)\n")
    v = Vitals(
        age_years=_ask_float("Age (years): "),
        temperature_c=_ask_float("Temperature (°C): "),
        pulse_bpm=_ask_int("Pulse (bpm): "),
        resp_rate=_ask_int("Respiratory rate (breaths/min): "),
        systolic_bp=_ask_int("Systolic BP (mmHg): "),
        spo2=_ask_int("SpO2 (%): "),
        is_pregnant=input("Pregnant? (y/N): ").strip().lower().startswith("y"),
    )
    text = input("\nDescribe symptoms (Gujarati/Hindi/English): ").strip()
    res = assess(vitals=v, symptom_text=text, lang="auto", kb=kb)
    print_result(res, lang)


def demo(lang):
    kb = SymptomKB.load()
    cases = [
        ("Child, fast breathing + low SpO2",
         Vitals(age_years=3, spo2=88, resp_rate=52, temperature_c=39.0),
         "શ્વાસ લેવામાં તકલીફ અને ખૂબ તાવ"),
        ("Adult, mild fever + cough",
         Vitals(age_years=30, temperature_c=38.2, pulse_bpm=96),
         "ખાંસी અને શરદી"),
        ("Adult, chest pain (danger sign)",
         Vitals(age_years=55, pulse_bpm=105),
         "छाती में दर्द"),
        ("Healthy checkup",
         Vitals(age_years=25, temperature_c=36.8, spo2=99, pulse_bpm=72),
         "everything normal"),
    ]
    for title, v, text in cases:
        print(f"\n### CASE: {title}")
        print_result(assess(vitals=v, symptom_text=text, lang="auto", kb=kb), lang)


def main(argv=None):
    p = argparse.ArgumentParser(description="Rural triage AI assistant")
    p.add_argument("--lang", default="en", choices=["en", "gu", "hi"],
                   help="language for result messages")
    p.add_argument("--demo", action="store_true", help="run built-in demo cases")
    args = p.parse_args(argv)

    try:
        if args.demo:
            demo(args.lang)
        else:
            interactive(args.lang)
    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())

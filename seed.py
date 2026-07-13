#!/usr/bin/env python3
"""Seed the triage database with a large, realistic set of past assessments.

This backfills history and dashboard stats with dynamic data (varied patients,
vitals, symptoms and dates) so the app looks alive on first run and the History
and Dashboard tabs have something meaningful to show.

Usage:
    python seed.py                 # add ~400 cases spread over the last 30 days
    python seed.py --count 800     # add more
    python seed.py --reset         # wipe existing rows first, then seed
    python seed.py --days 45       # spread over a longer window

It uses the SAME triage engine as the live app, so every seeded row's risk band
and score are computed exactly as a real assessment would be — not faked.
"""

import argparse
import os
import random
import sqlite3
from datetime import datetime, timedelta

from triage.engine import assess
from triage.storage import _DB_PATH, init_db, save_assessment
from triage.symptoms import SymptomKB
from triage.vitals import Vitals

KB = SymptomKB.load()

# Names by language so history looks locally plausible.
NAMES = {
    "gu": ["રમેશભાઈ", "સીતાબેન", "કિરણ", "મનીષા", "જયેશ", "ભાવના", "અલ્પેશ",
           "ગીતાબેન", "દિનેશ", "કોમલ", "હરેશ", "પ્રીતિ", "વિનોદ", "આરતી", "સુરેશ"],
    "hi": ["रमेश", "सीता", "मोहन", "अनीता", "राजू", "पूजा", "विकास",
           "सुनीता", "अजय", "कविता", "दीपक", "रेखा", "संजय", "ममता", "अमित"],
    "en": ["Ramesh", "Sita", "Mohan", "Anita", "Raju", "Pooja", "Vikas",
           "Sunita", "Ajay", "Kavita", "Deepak", "Rekha", "Sanjay", "Mamta", "Amit"],
}

# Realistic clinical vignettes: (symptom phrase per lang, vitals-factory).
# The vitals-factory takes the RNG so each case varies a little.
def _v(**kw):
    return kw

VIGNETTES = [
    # --- RED-leaning: danger signs / bad vitals ---
    ({"gu": "છાતીમાં દુખાવો, શ્વાસ ચઢે", "hi": "छाती में दर्द, सांस फूलना", "en": "chest pain, breathless"},
     lambda r: _v(age_years=r.randint(45, 75), pulse_bpm=r.randint(105, 130), spo2=r.randint(88, 94), systolic_bp=r.randint(95, 150))),
    ({"gu": "શ્વાસ લેવામાં તકલીફ અને ખૂબ તાવ", "hi": "सांस लेने में तकलीफ और तेज बुखार", "en": "difficulty breathing and high fever"},
     lambda r: _v(age_years=r.randint(2, 5), resp_rate=r.randint(48, 60), spo2=r.randint(85, 92), temperature_c=round(r.uniform(38.8, 40.2), 1))),
    ({"gu": "બેભાન થઈ ગયા", "hi": "बेहोश हो गए", "en": "unconscious, not responding"},
     lambda r: _v(age_years=r.randint(50, 80), pulse_bpm=r.randint(48, 120), systolic_bp=r.randint(80, 110), spo2=r.randint(89, 96))),
    ({"gu": "આંચકી આવી", "hi": "दौरा पड़ा, झटके", "en": "convulsions and fits"},
     lambda r: _v(age_years=r.randint(1, 30), temperature_c=round(r.uniform(38.5, 40.5), 1), pulse_bpm=r.randint(100, 140))),
    ({"gu": "ભારે રક્તસ્રાવ, લોહી બંધ નથી થતું", "hi": "भारी खून बहना, खून नहीं रुक रहा", "en": "severe bleeding, blood loss"},
     lambda r: _v(age_years=r.randint(18, 60), pulse_bpm=r.randint(110, 135), systolic_bp=r.randint(78, 100))),
    ({"gu": "સાપ કરડ્યો", "hi": "सांप ने काटा", "en": "snake bite on leg"},
     lambda r: _v(age_years=r.randint(12, 55), pulse_bpm=r.randint(95, 125), systolic_bp=r.randint(90, 120))),
    ({"gu": "ગર્ભાવસ્થામાં રક્તસ્રાવ", "hi": "गर्भावस्था में खून आना", "en": "pregnancy bleeding and pain"},
     lambda r: _v(age_years=r.randint(20, 38), is_pregnant=True, pulse_bpm=r.randint(100, 125), systolic_bp=r.randint(88, 115))),
    ({"gu": "મોઢું વાંકું, બોલવામાં તકલીફ", "hi": "मुंह टेढ़ा, बोलने में दिक्कत", "en": "face droop, slurred speech"},
     lambda r: _v(age_years=r.randint(55, 82), systolic_bp=r.randint(150, 195), pulse_bpm=r.randint(70, 100))),
    ({"gu": "ઝાડામાં લોહી, કાળા ઝાડા", "hi": "मल में खून, काला मल", "en": "blood in stool"},
     lambda r: _v(age_years=r.randint(30, 70), pulse_bpm=r.randint(95, 120), systolic_bp=r.randint(90, 120))),

    # --- YELLOW-leaning: moderate ---
    ({"gu": "ખૂબ તાવ અને ટાઢ", "hi": "तेज बुखार और ठंड लगना", "en": "high fever with chills"},
     lambda r: _v(age_years=r.randint(6, 60), temperature_c=round(r.uniform(38.5, 39.6), 1), pulse_bpm=r.randint(92, 112))),
    ({"gu": "ઝાડા અને ઉલટી, પાણી નથી પી શકતા", "hi": "दस्त और उल्टी, पानी नहीं पी पा रहा", "en": "diarrhea, vomiting, cannot drink"},
     lambda r: _v(age_years=r.randint(1, 12), temperature_c=round(r.uniform(37.5, 39.0), 1), pulse_bpm=r.randint(100, 130))),
    ({"gu": "કમળો, આંખ પીળી", "hi": "पीलिया, आंखें पीली", "en": "jaundice, yellow eyes"},
     lambda r: _v(age_years=r.randint(15, 55), temperature_c=round(r.uniform(37.0, 38.4), 1))),
    ({"gu": "પેશાબમાં બળતરા અને તાવ", "hi": "पेशाब में जलन और बुखार", "en": "burning urination and fever"},
     lambda r: _v(age_years=r.randint(18, 65), temperature_c=round(r.uniform(38.0, 39.2), 1), pulse_bpm=r.randint(88, 108))),
    ({"gu": "ઘરઘરાટી, દમનો હુમલો", "hi": "घरघराहट, दमे का दौरा", "en": "wheezing, asthma attack"},
     lambda r: _v(age_years=r.randint(8, 60), resp_rate=r.randint(24, 30), spo2=r.randint(92, 96))),
    ({"gu": "ગરદન અકડ અને માથું દુખે", "hi": "गर्दन में अकड़न और सिरदर्द", "en": "neck stiffness and headache"},
     lambda r: _v(age_years=r.randint(5, 40), temperature_c=round(r.uniform(37.6, 38.3), 1))),
    ({"gu": "તાવ", "hi": "बुखार", "en": "fever"},
     lambda r: _v(age_years=r.randint(10, 60), temperature_c=round(r.uniform(38.0, 38.6), 1), pulse_bpm=r.randint(72, 96))),
    ({"gu": "પેટમાં દુખાવો અને ઉલટી", "hi": "पेट दर्द और उल्टी", "en": "stomach pain and vomiting"},
     lambda r: _v(age_years=r.randint(12, 55), temperature_c=round(r.uniform(37.0, 37.9), 1), pulse_bpm=r.randint(74, 94))),
    ({"gu": "ચક્કર અને અશક્તિ", "hi": "चक्कर और कमजोरी", "en": "dizziness and weakness"},
     lambda r: _v(age_years=r.randint(30, 70), pulse_bpm=r.randint(76, 98), systolic_bp=r.randint(96, 118))),

    # --- GREEN-leaning: mild ---
    ({"gu": "ખાંસી અને શરદી", "hi": "खांसी और जुकाम", "en": "cough and cold"},
     lambda r: _v(age_years=r.randint(3, 60), temperature_c=round(r.uniform(36.6, 37.8), 1), pulse_bpm=r.randint(70, 92))),
    ({"gu": "શરીર દુખે, થાક", "hi": "बदन दर्द, थकान", "en": "body ache and tiredness"},
     lambda r: _v(age_years=r.randint(20, 65), temperature_c=round(r.uniform(36.5, 37.6), 1))),
    ({"gu": "ગળામાં દુખાવો", "hi": "गले में खराश", "en": "sore throat"},
     lambda r: _v(age_years=r.randint(5, 45), temperature_c=round(r.uniform(36.7, 37.9), 1))),
    ({"gu": "માથું દુખે", "hi": "हल्का सिरदर्द", "en": "mild headache"},
     lambda r: _v(age_years=r.randint(15, 60), pulse_bpm=r.randint(68, 88))),
    ({"gu": "બધું બરાબર, નિયમિત તપાસ", "hi": "सब ठीक, नियमित जांच", "en": "routine check-up, all normal"},
     lambda r: _v(age_years=r.randint(1, 70), temperature_c=round(r.uniform(36.4, 37.2), 1), pulse_bpm=r.randint(64, 88), spo2=r.randint(97, 100))),
]


def _reset(path):
    if os.path.exists(path):
        with sqlite3.connect(path) as conn:
            conn.execute("DELETE FROM assessments")
            conn.commit()
        print("  cleared existing assessments")


def seed(count, days, reset, path=_DB_PATH):
    init_db(path)
    if reset:
        _reset(path)

    rng = random.Random(20260712)          # deterministic → reproducible demo data
    now = datetime.now()
    bands = {"RED": 0, "YELLOW": 0, "GREEN": 0}

    # The vignette list is ordered RED-leaning → YELLOW-leaning → GREEN-leaning.
    # A real clinic sees mostly mild cases, so sample the milder (later) vignettes
    # far more often than the emergencies at the top.
    n_vig = len(VIGNETTES)
    weights = [1 + 3 * (i / n_vig) ** 2 for i in range(n_vig)]  # rises toward mild end

    for _ in range(count):
        phrases, vfac = rng.choices(VIGNETTES, weights=weights, k=1)[0]
        lang = rng.choice(["gu", "hi", "en"])
        name = rng.choice(NAMES[lang])
        vd = vfac(rng)
        vitals = Vitals(**vd)
        text = phrases[lang]

        res = assess(vitals=vitals, symptom_text=text, lang="auto", kb=KB)
        result = res.to_dict(lang)
        bands[result["risk"]] += 1

        # timestamp somewhere in the window, weighted toward recent days
        day_ago = int(rng.triangular(0, days, 0))
        ts = now - timedelta(days=day_ago,
                             hours=rng.randint(7, 20),
                             minutes=rng.randint(0, 59))
        created_at = ts.isoformat(timespec="seconds")

        save_assessment(
            result, vd, text,
            patient_name=name,
            age_years=vd.get("age_years"),
            created_at=created_at,
            path=path,
        )

    print(f"  seeded {count} assessments over the last {days} days")
    print(f"  bands -> RED {bands['RED']} | YELLOW {bands['YELLOW']} | GREEN {bands['GREEN']}")


def main():
    p = argparse.ArgumentParser(description="Seed the triage DB with sample data")
    p.add_argument("--count", type=int, default=400, help="how many assessments to add")
    p.add_argument("--days", type=int, default=30, help="spread over the last N days")
    p.add_argument("--reset", action="store_true", help="delete existing rows first")
    args = p.parse_args()

    print("=" * 52)
    print("  Seeding Rural Triage database with sample cases")
    print("=" * 52)
    seed(args.count, args.days, args.reset)
    print("  done. Start the server (python server.py) and open the app.")


if __name__ == "__main__":
    main()

"""Triage engine: combine vitals score + symptom hits into a risk flag.

Design goals:
  * Explainable  - every decision lists the reasons that drove it.
  * Safe-by-default - any single danger sign forces RED regardless of points.
  * Offline      - pure Python, no network, no heavy deps.
"""

from dataclasses import dataclass, field
from typing import List, Optional

from .messages import DISCLAIMER, localize
from .symptoms import SymptomHit, SymptomKB, match_symptoms
from .vitals import Vitals, VitalScore, score_vitals

# Total-point thresholds when NO hard danger sign is present.
YELLOW_THRESHOLD = 2
RED_THRESHOLD = 4


@dataclass
class TriageResult:
    risk: str                                   # "RED" | "YELLOW" | "GREEN"
    total_points: int
    reasons: List[str] = field(default_factory=list)
    symptom_hits: List[SymptomHit] = field(default_factory=list)
    vital_score: Optional[VitalScore] = None

    def to_dict(self, lang: str = "en") -> dict:
        msg = localize(self.risk, lang)
        return {
            "risk": self.risk,
            "label": msg["label"],
            "action": msg["action"],
            "spoken": msg["spoken"],
            "total_points": self.total_points,
            "reasons": self.reasons,
            "symptoms": [h.canonical_en for h in self.symptom_hits],
            "disclaimer": DISCLAIMER.get(lang, DISCLAIMER["en"]),
        }


def assess(
    vitals: Optional[Vitals] = None,
    symptom_text: str = "",
    lang: str = "auto",
    kb: Optional[SymptomKB] = None,
) -> TriageResult:
    """Run full triage and return an explainable result."""
    reasons: List[str] = []
    total = 0
    danger = False

    vscore = None
    if vitals is not None:
        vscore = score_vitals(vitals)
        total += vscore.points
        danger = danger or vscore.danger
        reasons.extend(vscore.reasons)

    hits: List[SymptomHit] = []
    if symptom_text.strip():
        kb = kb or SymptomKB.load()
        hits = match_symptoms(symptom_text, kb, lang=lang)
        for h in hits:
            total += h.weight
            danger = danger or h.danger
            flag = " [DANGER SIGN]" if h.danger else ""
            reasons.append(f"Symptom: {h.canonical_en}{flag} (+{h.weight})")

    # --- decide band ---
    if danger or total >= RED_THRESHOLD:
        risk = "RED"
    elif total >= YELLOW_THRESHOLD:
        risk = "YELLOW"
    else:
        risk = "GREEN"

    if not reasons:
        reasons.append("No abnormal vitals or symptoms detected.")

    return TriageResult(
        risk=risk,
        total_points=total,
        reasons=reasons,
        symptom_hits=hits,
        vital_score=vscore,
    )

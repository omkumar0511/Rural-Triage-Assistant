"""Deterministic, age-aware vital-sign scoring.

This is intentionally rule-based (not a black-box model): every point is
explainable, it runs instantly offline, and clinicians can audit the thresholds.
Thresholds are inspired by MEWS/NEWS early-warning scores and WHO IMCI, but MUST
be validated by a clinician before real deployment.

Each vital contributes points; higher points = higher risk. The engine maps the
total plus any danger flags to a Green/Yellow/Red band.
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class Vitals:
    """Raw vitals as entered at the clinic. Any field may be None (not measured)."""
    age_years: Optional[float] = None
    temperature_c: Optional[float] = None      # body temperature, Celsius
    pulse_bpm: Optional[int] = None             # heart rate, beats/min
    resp_rate: Optional[int] = None             # breaths/min
    systolic_bp: Optional[int] = None           # mmHg
    spo2: Optional[int] = None                  # oxygen saturation, %
    is_pregnant: bool = False


@dataclass
class VitalScore:
    points: int = 0
    danger: bool = False                        # a single-vital red-flag was hit
    reasons: List[str] = field(default_factory=list)

    def add(self, pts: int, reason: str, danger: bool = False):
        self.points += pts
        if danger:
            self.danger = True
        self.reasons.append(f"{reason} (+{pts})")


def _is_child(age: Optional[float]) -> bool:
    return age is not None and age < 5


def score_vitals(v: Vitals) -> VitalScore:
    """Return an explainable score for the given vitals."""
    s = VitalScore()
    child = _is_child(v.age_years)

    # --- Oxygen saturation (SpO2) --- strongest single indicator
    if v.spo2 is not None:
        if v.spo2 < 90:
            s.add(3, f"SpO2 critically low ({v.spo2}%)", danger=True)
        elif v.spo2 < 94:
            s.add(2, f"SpO2 low ({v.spo2}%)")

    # --- Respiratory rate --- age-dependent
    if v.resp_rate is not None:
        if child:
            if v.resp_rate >= 50:
                s.add(3, f"Very fast breathing for child ({v.resp_rate}/min)", danger=True)
            elif v.resp_rate >= 40:
                s.add(2, f"Fast breathing for child ({v.resp_rate}/min)")
        else:
            if v.resp_rate >= 30 or v.resp_rate <= 8:
                s.add(3, f"Abnormal respiratory rate ({v.resp_rate}/min)", danger=True)
            elif v.resp_rate >= 25:
                s.add(2, f"Fast breathing ({v.resp_rate}/min)")

    # --- Temperature ---
    if v.temperature_c is not None:
        if v.temperature_c >= 39.5 or v.temperature_c < 35.0:
            s.add(2, f"Dangerous temperature ({v.temperature_c}°C)")
        elif v.temperature_c >= 38.0:
            s.add(1, f"Fever ({v.temperature_c}°C)")

    # --- Pulse --- (adult thresholds; infants naturally run faster)
    if v.pulse_bpm is not None and not child:
        if v.pulse_bpm >= 130 or v.pulse_bpm <= 40:
            s.add(2, f"Abnormal pulse ({v.pulse_bpm} bpm)")
        elif v.pulse_bpm >= 110:
            s.add(1, f"Fast pulse ({v.pulse_bpm} bpm)")

    # --- Blood pressure (adults) ---
    if v.systolic_bp is not None and not child:
        if v.systolic_bp < 90:
            s.add(3, f"Low blood pressure / shock risk ({v.systolic_bp} mmHg)", danger=True)
        elif v.systolic_bp >= 180:
            s.add(2, f"Very high blood pressure ({v.systolic_bp} mmHg)")

    # --- Pregnancy raises baseline caution ---
    if v.is_pregnant and s.points > 0:
        s.add(1, "Pregnant — lower threshold for referral")

    return s

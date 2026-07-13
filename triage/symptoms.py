"""Regional-language symptom NLP (Gujarati / Hindi / English).

Lightweight, dependency-free keyword+fuzzy matcher that maps messy free-text in
regional languages onto a controlled symptom vocabulary loaded from
data/symptoms.json. This runs fully offline on low-end devices.

For higher accuracy you can later swap the matcher for an AI4Bharat / Bhashini
model, but the interface (match_symptoms -> List[SymptomHit]) stays the same.
"""

import json
import os
import re
import unicodedata
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from typing import Dict, List

_DATA_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "symptoms.json")


@dataclass
class SymptomHit:
    id: str
    canonical_en: str
    weight: int
    danger: bool
    matched_text: str


@dataclass
class SymptomKB:
    """Loaded symptom knowledge base."""
    entries: List[dict] = field(default_factory=list)
    categories: Dict[str, dict] = field(default_factory=dict)

    @classmethod
    def load(cls, path: str = _DATA_PATH) -> "SymptomKB":
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return cls(entries=data["symptoms"], categories=data.get("categories", {}))

    def public(self) -> dict:
        """A trimmed, UI-friendly view (no raw keyword lists) for GET /api/symptoms.

        The web front-end uses this to render clickable, localized symptom chips
        grouped by category — so the UI is driven by data, not hard-coded.
        """
        items = [
            {
                "id": e["id"],
                "name": e.get("name", {"en": e["canonical_en"]}),
                "canonical_en": e["canonical_en"],
                "category": e.get("category", "general"),
                "weight": e["weight"],
                "danger": e["danger"],
                # one representative keyword per language to insert into the box
                "example": {
                    l: (e["keywords"].get(l) or [e["canonical_en"]])[0]
                    for l in ("en", "gu", "hi")
                },
            }
            for e in self.entries
        ]
        return {"categories": self.categories, "symptoms": items}


def _normalize(text: str) -> str:
    """Lowercase, strip accents/punctuation, collapse whitespace.

    Indic scripts are largely unaffected by casing but we still normalize
    unicode form so visually identical strings compare equal.
    """
    text = unicodedata.normalize("NFKC", text)
    text = text.lower()
    text = re.sub(r"[^\w઀-૿ऀ-ॿ\s]", " ", text)  # keep Gujarati+Devanagari
    text = re.sub(r"\s+", " ", text)
    return text.strip()


def _fuzzy_contains(haystack: str, needle: str, threshold: float = 0.86) -> bool:
    """True if `needle` appears in `haystack`, allowing small spelling/ASR slips."""
    needle = needle.strip()
    if not needle:
        return False
    if needle in haystack:
        return True
    # slide a window of the needle's length across the text for fuzzy matches
    nlen = len(needle)
    if nlen < 4:
        return False
    for i in range(0, max(1, len(haystack) - nlen + 1)):
        window = haystack[i:i + nlen]
        if SequenceMatcher(None, window, needle).ratio() >= threshold:
            return True
    return False


def match_symptoms(text: str, kb: SymptomKB, lang: str = "auto") -> List[SymptomHit]:
    """Extract symptom hits from free text in gu/hi/en (or auto = try all)."""
    norm = _normalize(text)
    langs = [lang] if lang in ("gu", "hi", "en") else ["gu", "hi", "en"]
    hits: Dict[str, SymptomHit] = {}

    for entry in kb.entries:
        for l in langs:
            for kw in entry["keywords"].get(l, []):
                if _fuzzy_contains(norm, _normalize(kw)):
                    hits[entry["id"]] = SymptomHit(
                        id=entry["id"],
                        canonical_en=entry["canonical_en"],
                        weight=entry["weight"],
                        danger=entry["danger"],
                        matched_text=kw,
                    )
                    break  # one keyword is enough per symptom+language
    # de-duplicated by symptom id, ordered by weight (most severe first)
    return sorted(hits.values(), key=lambda h: h.weight, reverse=True)

"""Low-cost rural triage AI package.

Offline-first, explainable triage for low-bandwidth clinics.
Modules:
    vitals   - deterministic vital-sign scoring (age-aware, MEWS-inspired)
    symptoms - regional-language (Gujarati/Hindi/English) symptom NLP
    engine   - combines vitals + symptoms into a risk flag
    messages - localized result strings
"""

__version__ = "1.0.0"

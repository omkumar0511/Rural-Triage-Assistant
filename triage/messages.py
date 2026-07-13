"""Localized result strings (Gujarati / Hindi / English).

Kept separate so a TTS layer (AI4Bharat IndicTTS / Bhashini) can read the
`spoken` field aloud for low-literacy users.
"""

RISK_MESSAGES = {
    "RED": {
        "en": {
            "label": "HIGH RISK",
            "action": "Refer to hospital / doctor immediately.",
            "spoken": "High risk. Refer this patient to a hospital immediately.",
        },
        "gu": {
            "label": "ઉચ્ચ જોખમ",
            "action": "તાત્કાલિક હોસ્પિટલ / ડૉક્ટર પાસે મોકલો.",
            "spoken": "ઉચ્ચ જોખમ. આ દર્દીને તાત્કાલિક હોસ્પિટલ મોકલો.",
        },
        "hi": {
            "label": "उच्च जोखिम",
            "action": "तुरंत अस्पताल / डॉक्टर के पास भेजें।",
            "spoken": "उच्च जोखिम। इस मरीज को तुरंत अस्पताल भेजें।",
        },
    },
    "YELLOW": {
        "en": {
            "label": "MEDIUM RISK",
            "action": "Monitor closely; consult a doctor today.",
            "spoken": "Medium risk. Monitor the patient and consult a doctor today.",
        },
        "gu": {
            "label": "મધ્યમ જોખમ",
            "action": "નજીકથી દેખરેખ રાખો; આજે જ ડૉક્ટરની સલાહ લો.",
            "spoken": "મધ્યમ જોખમ. દર્દી પર દેખરેખ રાખો અને આજે ડૉક્ટરની સલાહ લો.",
        },
        "hi": {
            "label": "मध्यम जोखिम",
            "action": "नजदीकी निगरानी रखें; आज ही डॉक्टर से सलाह लें।",
            "spoken": "मध्यम जोखिम। मरीज पर निगरानी रखें और आज डॉक्टर से सलाह लें।",
        },
    },
    "GREEN": {
        "en": {
            "label": "LOW RISK",
            "action": "Home care; return if symptoms worsen.",
            "spoken": "Low risk. Advise home care and return if symptoms get worse.",
        },
        "gu": {
            "label": "ઓછું જોખમ",
            "action": "ઘરે સંભાળ; લક્ષણો વધે તો પાછા આવો.",
            "spoken": "ઓછું જોખમ. ઘરે સંભાળ રાખો, લક્ષણો વધે તો પાછા આવો.",
        },
        "hi": {
            "label": "कम जोखिम",
            "action": "घर पर देखभाल; लक्षण बढ़ें तो लौट आएं।",
            "spoken": "कम जोखिम। घर पर देखभाल करें, लक्षण बढ़ें तो लौट आएं।",
        },
    },
}

DISCLAIMER = {
    "en": "This tool ASSISTS triage only. It does not diagnose. A qualified health worker must decide.",
    "gu": "આ સાધન માત્ર ટ્રાયજમાં મદદ કરે છે. તે નિદાન કરતું નથી. લાયક આરોગ્ય કર્મચારીએ નિર્ણય લેવો.",
    "hi": "यह उपकरण केवल ट्रायज में मदद करता है। यह निदान नहीं करता। योग्य स्वास्थ्यकर्मी निर्णय ले।",
}


def localize(risk: str, lang: str = "en") -> dict:
    lang = lang if lang in ("gu", "hi", "en") else "en"
    return RISK_MESSAGES[risk][lang]

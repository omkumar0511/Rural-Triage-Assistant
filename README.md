# Low-Cost Rural Triage AI Assistant

An **offline, explainable** triage assistant for low-bandwidth rural clinics.
It takes basic **vitals** and a **symptom description in Gujarati / Hindi / English**
and flags each patient as 🟢 **GREEN** (low), 🟡 **YELLOW** (medium) or
🔴 **RED** (high risk) — so limited staff can prioritise urgent cases.

> ⚠️ **This tool assists triage only. It does not diagnose and must not replace a
> qualified health worker.** Thresholds are inspired by MEWS/NEWS and WHO IMCI and
> **must be validated by a clinician before real-world use.**

---

## Why it fits the problem

| Requirement | How this project meets it |
|---|---|
| Low bandwidth / low cost | Pure Python **standard library** — no internet, no paid API, runs on a cheap laptop/phone |
| Regional language (Gujarati) | Symptom NLP matches Gujarati + Hindi + English keywords with fuzzy tolerance for typos/ASR slips |
| Flag high-risk cases | Deterministic vitals scoring + danger-sign rules → Green/Yellow/Red |
| Usable by non-doctors | Healthcare-themed web app, tap-to-add symptom chips, colour-coded output, optional spoken result (browser TTS) |
| One language at a time | A single **language dropdown** re-labels the **entire** interface (not just the result) into Gujarati, Hindi **or** English |
| Trustworthy | Every decision lists **why** (fully explainable, auditable) |

## What's in the interactive UI

The web app (served at `http://localhost:8000`) has three working tabs:

- **Assess** — patient + vitals + symptoms form. Type free-text in any of the three
  languages, **or tap symptom chips** that are generated dynamically from the
  knowledge base (`GET /api/symptoms`). Result shows a colour-coded risk dial,
  an explainable "why" list, and can be read aloud.
- **History** — recent saved cases pulled live from the database, filterable by
  risk band.
- **Dashboard** — KPI cards, a risk-breakdown bar chart, and a 14-day
  cases-over-time trend chart (drawn offline with inline SVG, no libraries).

The **language dropdown** in the header switches the whole site to a single
language and remembers your choice (localStorage).

---

## Project structure

```
AI model/
├── triage/
│   ├── vitals.py     # age-aware vital-sign scoring (MEWS/IMCI-inspired)
│   ├── symptoms.py   # Gujarati/Hindi/English symptom NLP (offline, fuzzy)
│   ├── engine.py     # combines vitals + symptoms → risk flag (explainable)
│   ├── messages.py   # localized result strings (gu/hi/en) + TTS text
│   └── storage.py    # SQLite storage of assessments (history + stats)
├── data/
│   ├── symptoms.json # symptom knowledge base (edit to add symptoms/keywords)
│   └── triage.db     # auto-created SQLite DB of saved assessments
├── web/
│   └── index.html    # interactive, healthcare-themed web app (gu/hi/en, dynamic)
├── tests/
│   └── test_triage.py
├── cli.py            # interactive command-line assistant
├── server.py         # offline backend: web UI + JSON API (stdlib only)
├── seed.py           # fill the DB with ~500 realistic sample cases (dynamic data)
├── start.bat         # one-click launcher for Windows (auto-seeds on first run)
├── requirements.txt
└── README.md
```

The knowledge base ships with **32 symptoms across 7 clinical categories** (heart &
breathing, brain & nerves, fever & infection, stomach & digestion, pregnancy &
newborn, injury & bleeding, general) — extend it by editing `data/symptoms.json`.

---

## Quick start (Windows — your `D:\AI model` folder)

You need **Python 3.8+** installed.

### Easiest — double-click `start.bat`
It launches the backend and opens **http://localhost:8000** in your browser.

### Or from a terminal (Command Prompt / PowerShell)
```bat
cd /d "D:\AI model"

:: Start the backend, then open http://localhost:8000
py server.py

:: Other ways to use it:
py seed.py --reset --count 500 :: fill the DB with sample cases (History/Dashboard)
py cli.py --demo --lang gu     :: built-in demo cases
py cli.py --lang gu            :: interactive command line
py tests\test_triage.py        :: run the tests
```

> `start.bat` seeds the database automatically the first time you run it, so the
> History and Dashboard tabs have data straight away. Re-run `py seed.py --reset`
> any time to refresh the sample data.
If `py` isn't recognised, use `python`. On macOS/Linux use `python3`.

> ⚠️ **The form only responds when the backend is running.** If you open
> `web/index.html` by double-clicking it (a `file://` page) without starting
> `server.py`, the page shows a red "backend not running" banner and Assess
> won't work. Always start the backend first (`start.bat` or `py server.py`)
> and use **http://localhost:8000**.

---

## Using the web app

1. Start the backend (`start.bat` or `py server.py`).
2. Open **http://localhost:8000** in any browser (even a phone on the same
   Wi-Fi/hotspot — no internet needed).
3. Fill in whichever vitals were measured (blank fields are ignored) and type
   symptoms in Gujarati. Use **નમૂનો** to auto-fill a sample, **સાફ** to clear.
4. Press **તપાસો / Assess** → colour-coded result with reasons, spoken aloud,
   and saved to history (open **📋 તાજેતરના કેસ** to review recent cases).

The UI is interactive: it checks the backend on load, shows a spinner while
assessing, and displays errors inline instead of failing silently.

### Backend JSON API

| Method & path | Purpose |
|---|---|
| `GET  /api/health`   | liveness check (UI uses this) |
| `GET  /api/symptoms` | knowledge base for the UI's dynamic symptom chips |
| `POST /api/triage`   | run + save an assessment |
| `GET  /api/history?limit=N` | recent saved assessments (newest first) |
| `GET  /api/stats`    | counts by risk band |
| `GET  /api/trend?days=N` | per-day case counts for the dashboard trend chart |

```
POST /api/triage
{
  "lang": "gu",
  "patient_name": "રમેશભાઈ",
  "symptom_text": "છાતીમાં દુખાવો, શ્વાસ ચઢે",
  "vitals": { "age_years": 55, "spo2": 90, "pulse_bpm": 110 }
}
```
Returns `{ risk, label, action, spoken, total_points, reasons, symptoms,
disclaimer, saved_id }`. Assessments are stored in `data/triage.db` (SQLite).

---

## How the risk decision works

1. **Vitals** → points (SpO₂, respiratory rate, temperature, pulse, BP), with
   **child (<5)** and **pregnancy** adjustments.
2. **Symptoms** → matched against the knowledge base; each adds points, some are
   **danger signs** (chest pain, breathlessness, convulsions, unconsciousness,
   severe bleeding, pregnancy bleeding…).
3. **Decision:** any danger sign **or** total ≥ 4 → **RED**; total ≥ 2 → **YELLOW**;
   otherwise **GREEN**.

All thresholds live in `triage/vitals.py`, `triage/engine.py` and
`data/symptoms.json` — easy for a clinician to review and tune.

---

## Extending it

- **Add symptoms / dialect words:** edit `data/symptoms.json` (no code change).
- **Real Gujarati speech-to-text:** plug **Bhashini** (free, Govt. of India) or
  **AI4Bharat IndicWhisper** in front of `match_symptoms()`.
- **Better NLP:** replace the fuzzy matcher in `symptoms.py` with an embedding /
  intent model — the `match_symptoms(text, kb) -> [SymptomHit]` interface stays.
- **Sync & records:** add SQLite storage and a "sync when online" queue for
  referral tracking.

---

## Safety & privacy checklist before any real use

- [ ] Thresholds reviewed & signed off by a qualified clinician
- [ ] Validated against real/retrospective cases vs. doctor triage
- [ ] Tested with actual ASHA workers on low-end devices
- [ ] Patient data encrypted; complies with India DPDP Act
- [ ] Clear disclaimer shown; health worker can always override the flag

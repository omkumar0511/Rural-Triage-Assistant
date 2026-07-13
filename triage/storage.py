"""Lightweight patient-assessment storage using SQLite (standard library).

Every triage run is saved so a clinic can review history, track referrals, and
later sync to a central server when connectivity returns. No external DB needed.
"""

import json
import os
import sqlite3
from datetime import datetime
from typing import List, Optional

_DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "triage.db")


def _connect(path: str):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(path: str = _DB_PATH) -> None:
    with _connect(path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS assessments (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                created_at    TEXT    NOT NULL,
                patient_name  TEXT,
                age_years     REAL,
                risk          TEXT    NOT NULL,
                total_points  INTEGER NOT NULL,
                symptom_text  TEXT,
                vitals_json   TEXT,
                reasons_json  TEXT
            )
            """
        )
        conn.commit()


def save_assessment(
    result_dict: dict,
    vitals: dict,
    symptom_text: str,
    patient_name: Optional[str] = None,
    age_years: Optional[float] = None,
    created_at: Optional[str] = None,
    path: str = _DB_PATH,
) -> int:
    """Persist one assessment; returns the new row id.

    `created_at` lets a seeder backfill historical timestamps; when omitted the
    current time is used.
    """
    init_db(path)
    with _connect(path) as conn:
        cur = conn.execute(
            """
            INSERT INTO assessments
              (created_at, patient_name, age_years, risk, total_points,
               symptom_text, vitals_json, reasons_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                created_at or datetime.now().isoformat(timespec="seconds"),
                patient_name,
                age_years,
                result_dict["risk"],
                result_dict["total_points"],
                symptom_text,
                json.dumps(vitals, ensure_ascii=False),
                json.dumps(result_dict["reasons"], ensure_ascii=False),
            ),
        )
        conn.commit()
        return cur.lastrowid


def recent_assessments(limit: int = 20, path: str = _DB_PATH) -> List[dict]:
    """Return the most recent assessments (newest first)."""
    if not os.path.exists(path):
        return []
    init_db(path)
    with _connect(path) as conn:
        rows = conn.execute(
            "SELECT id, created_at, patient_name, age_years, risk, total_points, "
            "symptom_text FROM assessments ORDER BY created_at DESC, id DESC LIMIT ?",
            (limit,),
        ).fetchall()
    return [dict(r) for r in rows]


def stats(path: str = _DB_PATH) -> dict:
    """Aggregate counts by risk band (for a simple dashboard)."""
    counts = {"RED": 0, "YELLOW": 0, "GREEN": 0, "total": 0}
    if not os.path.exists(path):
        return counts
    init_db(path)
    with _connect(path) as conn:
        for risk, n in conn.execute(
            "SELECT risk, COUNT(*) FROM assessments GROUP BY risk"
        ).fetchall():
            counts[risk] = n
            counts["total"] += n
    return counts


def daily_counts(days: int = 14, path: str = _DB_PATH) -> List[dict]:
    """Per-day case counts by risk band for the last `days` days (for a trend
    chart on the dashboard). Newest day last."""
    if not os.path.exists(path):
        return []
    init_db(path)
    with _connect(path) as conn:
        rows = conn.execute(
            """
            SELECT substr(created_at, 1, 10) AS day, risk, COUNT(*) AS n
            FROM assessments
            GROUP BY day, risk
            ORDER BY day
            """
        ).fetchall()
    by_day: dict = {}
    for r in rows:
        d = by_day.setdefault(r["day"], {"day": r["day"], "RED": 0, "YELLOW": 0, "GREEN": 0, "total": 0})
        d[r["risk"]] = r["n"]
        d["total"] += r["n"]
    ordered = sorted(by_day.values(), key=lambda d: d["day"])
    return ordered[-days:]

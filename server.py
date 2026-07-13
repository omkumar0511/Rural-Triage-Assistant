#!/usr/bin/env python3
"""Offline backend for the Rural Triage assistant (Python standard library only).

Endpoints
    GET  /                -> the web UI (web/index.html)
    GET  /web/<file>      -> static assets
    GET  /api/health      -> {"status":"ok"} (UI uses this to detect the backend)
    POST /api/triage      -> run triage, save it, return JSON result
    GET  /api/history     -> recent saved assessments
    GET  /api/stats       -> counts by risk band

CORS is enabled so the UI works even when index.html is opened directly
(file://). All responses are UTF-8 JSON so Gujarati text is preserved.

Run:
    python server.py                # http://localhost:8000
    python server.py --port 9000
"""

import argparse
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from triage.engine import assess
from triage.storage import (
    daily_counts,
    init_db,
    recent_assessments,
    save_assessment,
    stats,
)
from triage.symptoms import SymptomKB
from triage.vitals import Vitals

_KB = SymptomKB.load()
_WEB_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "web"))


class Handler(BaseHTTPRequestHandler):
    server_version = "RuralTriage/1.1"

    # ---- helpers -------------------------------------------------------
    def _cors(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body if isinstance(body, bytes) else body.encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self._cors()
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def _json(self, code, obj):
        self._send(code, json.dumps(obj, ensure_ascii=False))

    def log_message(self, fmt, *args):
        # concise one-line log so clinic staff can see activity
        print(f"  {self.command} {self.path} -> {args[1] if len(args) > 1 else ''}")

    # ---- HTTP verbs ----------------------------------------------------
    def do_OPTIONS(self):
        self.send_response(204)
        self._cors()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        route = parsed.path
        qs = parse_qs(parsed.query)
        if route.startswith("/api/health"):
            return self._json(200, {"status": "ok", "service": "rural-triage"})
        if route.startswith("/api/symptoms"):
            return self._json(200, _KB.public())
        if route.startswith("/api/history"):
            try:
                limit = max(1, min(500, int(qs.get("limit", ["50"])[0])))
            except (ValueError, TypeError):
                limit = 50
            return self._json(200, {"items": recent_assessments(limit)})
        if route.startswith("/api/stats"):
            return self._json(200, stats())
        if route.startswith("/api/trend"):
            try:
                days = max(1, min(60, int(qs.get("days", ["14"])[0])))
            except (ValueError, TypeError):
                days = 14
            return self._json(200, {"days": daily_counts(days)})
        return self._serve_static()

    def do_POST(self):
        if self.path.rstrip("/") != "/api/triage":
            return self._json(404, {"error": "unknown endpoint"})
        try:
            length = int(self.headers.get("Content-Length", 0) or 0)
            raw = self.rfile.read(length) if length else b"{}"
            payload = json.loads(raw.decode("utf-8") or "{}")
        except (ValueError, UnicodeDecodeError) as e:
            return self._json(400, {"error": f"invalid JSON: {e}"})

        vd = payload.get("vitals", {}) or {}
        try:
            vitals = Vitals(
                age_years=_num(vd.get("age_years")),
                temperature_c=_num(vd.get("temperature_c")),
                pulse_bpm=_num(vd.get("pulse_bpm")),
                resp_rate=_num(vd.get("resp_rate")),
                systolic_bp=_num(vd.get("systolic_bp")),
                spo2=_num(vd.get("spo2")),
                is_pregnant=bool(vd.get("is_pregnant", False)),
            )
        except (TypeError, ValueError) as e:
            return self._json(400, {"error": f"invalid vitals: {e}"})

        symptom_text = str(payload.get("symptom_text", "") or "")
        lang = payload.get("lang", "en")
        res = assess(vitals=vitals, symptom_text=symptom_text, lang="auto", kb=_KB)
        result = res.to_dict(lang)

        # persist (never let a storage error break the response)
        try:
            rid = save_assessment(
                result, vd, symptom_text,
                patient_name=payload.get("patient_name"),
                age_years=vd.get("age_years"),
            )
            result["saved_id"] = rid
        except Exception as e:  # noqa: BLE001
            result["saved_id"] = None
            result["save_error"] = str(e)

        return self._json(200, result)

    # ---- static files --------------------------------------------------
    def _serve_static(self):
        path = "/index.html" if self.path in ("/", "") else self.path
        path = path.split("?", 1)[0]
        if path.startswith("/web/"):
            path = path[len("/web/"):]
        fname = os.path.normpath(path.lstrip("/"))
        full = os.path.abspath(os.path.join(_WEB_DIR, fname))
        if not full.startswith(_WEB_DIR) or not os.path.isfile(full):
            return self._send(404, "Not found", "text/plain; charset=utf-8")
        ctype = {
            ".html": "text/html; charset=utf-8",
            ".css": "text/css; charset=utf-8",
            ".js": "application/javascript; charset=utf-8",
        }.get(os.path.splitext(full)[1], "application/octet-stream")
        with open(full, "rb") as f:
            self._send(200, f.read(), ctype)


def _num(v):
    """Coerce '', None, or numeric string to float/None."""
    if v is None or v == "":
        return None
    return float(v)


def main():
    p = argparse.ArgumentParser(description="Rural triage backend")
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--host", default="127.0.0.1")
    args = p.parse_args()

    init_db()
    srv = ThreadingHTTPServer((args.host, args.port), Handler)
    print("=" * 56)
    print("  Rural Triage backend is running")
    print(f"  Open this in your browser:  http://localhost:{args.port}")
    print("  Press Ctrl+C to stop")
    print("=" * 56)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nStopped.")


if __name__ == "__main__":
    main()

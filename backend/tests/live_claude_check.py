"""Manual live check: send the two fictional demo transcripts to Claude and report quote verification.

Uses your real ANTHROPIC_API_KEY from backend/.env (costs a few cents). Does not touch the database.
Run from backend/:  .venv314\\Scripts\\python.exe tests\\live_claude_check.py
"""

import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from dotenv import load_dotenv  # noqa: E402

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from app import ai  # noqa: E402
from app.safety import rule_alerts  # noqa: E402
from app.seed import PATIENTS, SAMPLES  # noqa: E402

allergies = {p["full_name"]: p["allergies"] for p in PATIENTS}

for s in SAMPLES:
    t = time.time()
    draft = ai.generate_draft(s["text"], s["language"])
    note = ai.build_note_content(draft, s["text"])
    alerts = rule_alerts(s["text"], allergies.get(s["suggested_patient"], []), note["sections"])
    items = [it for v in note["sections"].values() for it in v]
    counts = {k: sum(1 for it in items if it["verification"] == k) for k in ("verified", "approximate", "not_found")}
    print(f"\n=== {s['title']}  ({time.time() - t:.1f}s, model {ai.MODEL})")
    print(f"detected language: {note['detected_language']} | items: {len(items)} | {counts}")
    for key, vals in note["sections"].items():
        for it in vals:
            print(f"  [{it['verification'][:5]}] {key}: {it['text']}  <- \"{it['source_quote']}\"")
    print("  missing:", note["missing_information"])
    print("  contradictions:", [c["description"] for c in note["contradictions"]])
    print("  rule alerts:", [a["type"] for a in alerts])

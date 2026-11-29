"""Throwaway preview backend for screenshotting the note-review UI without a Claude key.

Uses a temporary database and the FAKE draft from tests. Never point this at real data.
Run from backend/:  .venv\\Scripts\\python.exe tests\\ui_preview_server.py
"""

import os
import sys
import tempfile
from pathlib import Path

os.environ["T2C_DATA_DIR"] = tempfile.mkdtemp(prefix="t2c_preview_")
os.environ["ANTHROPIC_API_KEY"] = "preview-not-a-real-key"  # only so the UI enables the button; never called
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402

from app import ai  # noqa: E402
from test_flow import fake_draft  # noqa: E402

ai.generate_draft = fake_draft

from app.main import app  # noqa: E402

if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8001)

"""Vercel entrypoint for the backend project (Root Directory: backend).

Importing through the `app` package keeps the relative imports in app/main.py working.
Locally, keep using:  python -m uvicorn app.main:app --port 8000
"""

from app.main import app  # noqa: F401

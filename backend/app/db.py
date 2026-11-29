from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

import os

ON_VERCEL = bool(os.getenv("VERCEL"))  # set automatically by Vercel at build and runtime

# On Vercel the deployment filesystem is read-only; only /tmp is writable, and it is
# per-instance and temporary, so data there resets (fine for a fictional-data demo).
_default_dir = Path("/tmp/talk2clinic") if ON_VERCEL else Path(__file__).resolve().parent.parent / "data"
DATA_DIR = Path(os.getenv("T2C_DATA_DIR") or _default_dir)
DATA_DIR.mkdir(parents=True, exist_ok=True)
AUDIO_DIR = DATA_DIR / "audio"
AUDIO_DIR.mkdir(exist_ok=True)

DATABASE_URL = f"sqlite:///{DATA_DIR / 'talk2clinic.db'}"

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

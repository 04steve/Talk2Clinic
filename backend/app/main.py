import copy
import os
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

from fastapi import Depends, FastAPI, File, HTTPException, UploadFile  # noqa: E402
from fastapi.middleware.cors import CORSMiddleware  # noqa: E402
from pydantic import BaseModel  # noqa: E402
from sqlalchemy import func, or_, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from . import ai, stt  # noqa: E402
from .audit import audit  # noqa: E402
from .db import AUDIO_DIR, Base, SessionLocal, engine, get_db  # noqa: E402
from .models import (  # noqa: E402
    Appointment, AuditLog, Consultation, FollowUp, Investigation, NoteVersion, Patient, Referral,
)
from .ratelimit import client_key, limit_audio, limit_draft, write_limiter  # noqa: E402
from .safety import rule_alerts  # noqa: E402
from .seed import SAMPLES, seed  # noqa: E402
from .workflow import REF_OUTSTANDING, appointment_out, followup_out, referral_out, router as workflow_router  # noqa: E402

Base.metadata.create_all(engine)
with SessionLocal() as _db:
    seed(_db)

app = FastAPI(title="Talk2Clinic API")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(workflow_router)


@app.middleware("http")
async def limit_writes(request, call_next):
    """Overall cap on state-changing requests per client (see ratelimit.py for limitations)."""
    if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.url.path.startswith("/api/"):
        retry = write_limiter.check(client_key(request))
        if retry:
            from fastapi.responses import JSONResponse

            return JSONResponse(
                {"detail": f"Too many requests. Please wait {retry} seconds and try again."},
                status_code=429, headers={"Retry-After": str(retry)},
            )
    return await call_next(request)


@app.on_event("startup")
def _warm_stt():
    if not os.getenv("T2C_TEST"):
        stt.warm_up()

AI_BANNER = "AI GENERATED - AWAITING CLINICIAN REVIEW"
ALLOWED_AUDIO = {".webm", ".wav", ".mp3", ".m4a", ".ogg", ".mp4", ".mpeg"}
MAX_AUDIO_BYTES = 50 * 1024 * 1024
OVERDUE_DAYS = 3
OPEN_INVESTIGATION = ("requested", "awaiting_sample", "sample_collected", "processing", "completed")


# ---------- Serializers ----------

def patient_out(p: Patient) -> dict:
    return {
        "id": p.id, "mrn": p.mrn, "full_name": p.full_name,
        "date_of_birth": p.date_of_birth.isoformat() if p.date_of_birth else None,
        "age": _age(p.date_of_birth), "sex": p.sex, "phone": p.phone,
        "emergency_contact": p.emergency_contact, "allergies": p.allergies or [],
        "conditions": p.conditions or [], "medications": p.medications or [],
        "registered_at": p.registered_at.isoformat(timespec="seconds"),
    }


def _age(dob: date | None) -> int | None:
    if not dob:
        return None
    t = date.today()
    return t.year - dob.year - ((t.month, t.day) < (dob.month, dob.day))


def investigation_out(i: Investigation) -> dict:
    overdue = i.status in OPEN_INVESTIGATION and i.requested_at < datetime.now() - timedelta(days=OVERDUE_DAYS)
    return {
        "id": i.id, "patient_id": i.patient_id, "patient_name": i.patient.full_name,
        "consultation_id": i.consultation_id, "test_name": i.test_name, "ordered_by": i.ordered_by,
        "status": i.status, "requested_at": i.requested_at.isoformat(timespec="minutes"),
        "updated_at": i.updated_at.isoformat(timespec="minutes"), "result": i.result, "overdue": overdue,
    }


def consultation_out(c: Consultation, full: bool = False) -> dict:
    d = {
        "id": c.id, "patient_id": c.patient_id, "patient_name": c.patient.full_name,
        "patient_mrn": c.patient.mrn, "clinician": c.clinician, "language": c.language,
        "status": c.status, "consent_confirmed": c.consent_confirmed,
        "created_at": c.created_at.isoformat(timespec="minutes"),
        "approved_at": c.approved_at.isoformat(timespec="minutes") if c.approved_at else None,
        "approved_by": c.approved_by,
    }
    if full:
        d.update({
            "patient": patient_out(c.patient),
            "has_audio": bool(c.audio_path),
            "transcript_source": c.transcript_source,
            "transcript_original": c.transcript_original,
            "transcript_segments": c.transcript_segments,
            "transcript_edited": c.transcript_edited,
            "note_versions": [
                {"id": v.id, "version": v.version, "kind": v.kind, "author": v.author,
                 "created_at": v.created_at.isoformat(timespec="seconds"), "content": v.content}
                for v in c.note_versions
            ],
        })
    return d


def get_consultation(db: Session, cid: int) -> Consultation:
    c = db.get(Consultation, cid)
    if not c:
        raise HTTPException(404, "Consultation not found")
    return c


def next_version(c: Consultation) -> int:
    return (c.note_versions[-1].version + 1) if c.note_versions else 1


def refresh_alerts(content: dict, c: Consultation) -> dict:
    content["rule_alerts"] = rule_alerts(c.transcript, c.patient.allergies or [], content["sections"])
    return content


# ---------- System ----------

@app.get("/api/health")
def health():
    return {"claude": ai.claude_configured(), "model": ai.MODEL, "stt": stt.stt_engine()}


@app.get("/api/samples")
def samples():
    return SAMPLES


@app.get("/api/dashboard")
def dashboard(db: Session = Depends(get_db)):
    today = datetime.combine(date.today(), datetime.min.time())
    count = lambda *where: db.scalar(select(func.count()).select_from(where[0]).where(*where[1:]))  # noqa: E731
    open_inv = db.scalars(select(Investigation).where(Investigation.status.in_(OPEN_INVESTIGATION))).all()
    referrals = [referral_out(r) for r in db.scalars(select(Referral)).all()]
    followups = [followup_out(f) for f in db.scalars(select(FollowUp).where(FollowUp.status == "open")).all()]

    def group(model, col):
        return {k: v for k, v in db.execute(select(col, func.count()).select_from(model).group_by(col)).all()}

    # Consultations per day, last 14 days (zero-filled).
    since = today - timedelta(days=13)
    per_day = {d: 0 for d in ((since + timedelta(days=i)).date().isoformat() for i in range(14))}
    for (created,) in db.execute(select(Consultation.created_at).where(Consultation.created_at >= since)).all():
        per_day[created.date().isoformat()] = per_day.get(created.date().isoformat(), 0) + 1

    return {
        "patients": count(Patient),
        "consultations_today": count(Consultation, Consultation.created_at >= today),
        "awaiting_approval": count(Consultation, Consultation.status == "drafted"),
        "approved": count(Consultation, Consultation.status == "approved"),
        "open_investigations": len(open_inv),
        "overdue_investigations": sum(1 for i in open_inv if investigation_out(i)["overdue"]),
        "results_awaiting_review": count(Investigation, Investigation.status == "result_available"),
        "pending_bookings": count(Appointment, Appointment.status == "requested"),
        "appointments_today": count(Appointment, Appointment.status.in_(("confirmed", "attended", "no_show")),
                                    Appointment.slot_start >= today,
                                    Appointment.slot_start < today + timedelta(days=1)),
        "referrals_waiting": sum(1 for r in referrals if r["status"] in REF_OUTSTANDING),
        "referrals_overdue": sum(1 for r in referrals if r["overdue"]),
        "followups_open": len(followups),
        "followups_overdue": sum(1 for f in followups if f["overdue"]),
        "charts": {
            "consultations_per_day": [{"date": d, "count": n} for d, n in per_day.items()],
            "appointment_status": group(Appointment, Appointment.status),
            "investigation_status": group(Investigation, Investigation.status),
            "referral_status": group(Referral, Referral.status),
        },
    }


# ---------- Patients ----------

class PatientIn(BaseModel):
    full_name: str
    date_of_birth: date | None = None
    sex: str | None = None
    phone: str | None = None
    emergency_contact: str | None = None
    allergies: list[str] = []
    conditions: list[str] = []
    medications: list[str] = []
    actor: str = "Reception"


@app.get("/api/patients")
def list_patients(q: str = "", db: Session = Depends(get_db)):
    stmt = select(Patient).order_by(Patient.full_name)
    if q:
        like = f"%{q.strip()}%"
        stmt = stmt.where(or_(Patient.full_name.ilike(like), Patient.mrn.ilike(like), Patient.phone.ilike(like)))
    return [patient_out(p) for p in db.scalars(stmt).all()]


@app.post("/api/patients", status_code=201)
def create_patient(body: PatientIn, db: Session = Depends(get_db)):
    if not body.full_name.strip():
        raise HTTPException(422, "Full name is required")
    n = (db.scalar(select(func.max(Patient.id))) or 0) + 1
    p = Patient(mrn=f"T2C-{n:04d}", **body.model_dump(exclude={"actor"}))
    db.add(p)
    db.flush()
    audit(db, body.actor, "register_patient", "patient", p.id, p.full_name)
    db.commit()
    return patient_out(p)


@app.get("/api/patients/{pid}")
def get_patient(pid: int, db: Session = Depends(get_db)):
    p = db.get(Patient, pid)
    if not p:
        raise HTTPException(404, "Patient not found")
    return {
        **patient_out(p),
        "consultations": [consultation_out(c) for c in p.consultations],
        "investigations": [investigation_out(i) for i in p.investigations],
        "appointments": [appointment_out(a) for a in db.scalars(
            select(Appointment).where(Appointment.patient_id == p.id).order_by(Appointment.created_at.desc())).all()],
        "referrals": [referral_out(r) for r in db.scalars(
            select(Referral).where(Referral.patient_id == p.id).order_by(Referral.screened_on.desc())).all()],
        "followups": [followup_out(f) for f in db.scalars(
            select(FollowUp).where(FollowUp.patient_id == p.id).order_by(FollowUp.due_date)).all()],
    }


# ---------- Consultations ----------

class ConsultationIn(BaseModel):
    patient_id: int
    clinician: str
    language: str = "en"
    consent_confirmed: bool


class TranscriptIn(BaseModel):
    text: str
    source: str | None = None  # 'typed' | 'sample' when no audio was transcribed
    actor: str


class NoteIn(BaseModel):
    content: dict
    actor: str


class ActorIn(BaseModel):
    actor: str
    reason: str | None = None


@app.get("/api/consultations")
def list_consultations(status: str | None = None, db: Session = Depends(get_db)):
    stmt = select(Consultation).order_by(Consultation.created_at.desc())
    if status:
        stmt = stmt.where(Consultation.status == status)
    return [consultation_out(c) for c in db.scalars(stmt).all()]


@app.post("/api/consultations", status_code=201)
def create_consultation(body: ConsultationIn, db: Session = Depends(get_db)):
    if not body.consent_confirmed:
        raise HTTPException(400, "Patient consent to record must be confirmed before starting.")
    if body.language not in ("en", "sw", "mixed"):
        raise HTTPException(422, "Language must be en, sw or mixed")
    if not db.get(Patient, body.patient_id):
        raise HTTPException(404, "Patient not found")
    c = Consultation(patient_id=body.patient_id, clinician=body.clinician, language=body.language,
                     consent_confirmed=True, consent_at=datetime.now())
    db.add(c)
    db.flush()
    audit(db, body.clinician, "start_consultation", "consultation", c.id, "consent confirmed")
    db.commit()
    return consultation_out(c, full=True)


@app.get("/api/consultations/{cid}")
def read_consultation(cid: int, db: Session = Depends(get_db)):
    return consultation_out(get_consultation(db, cid), full=True)


@app.post("/api/consultations/{cid}/audio", dependencies=[Depends(limit_audio)])
async def upload_audio(cid: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status in ("approved", "rejected"):
        raise HTTPException(409, "This consultation is closed.")
    ext = Path(file.filename or "").suffix.lower() or ".webm"
    if ext not in ALLOWED_AUDIO:
        raise HTTPException(415, f"Unsupported audio type {ext}. Use: {', '.join(sorted(ALLOWED_AUDIO))}")
    data = await file.read()
    if not data:
        raise HTTPException(422, "The audio file is empty.")
    if len(data) > MAX_AUDIO_BYTES:
        raise HTTPException(413, "Audio file is larger than 50 MB.")
    path = AUDIO_DIR / f"c{cid}-{uuid.uuid4().hex[:8]}{ext}"
    path.write_bytes(data)
    c.audio_path = str(path)
    audit(db, c.clinician, "upload_audio", "consultation", c.id, f"{len(data)} bytes")
    db.commit()

    try:
        result = stt.transcribe(str(path), c.language)
    except stt.STTUnavailable as e:
        raise HTTPException(503, str(e))
    except Exception as e:  # decoding errors etc.
        raise HTTPException(422, f"Could not transcribe this audio: {e}")
    if not result["text"].strip():
        raise HTTPException(422, "No speech was detected in the recording.")
    c.transcript_original = result["text"]
    c.transcript_segments = result["segments"]
    c.transcript_edited = None
    c.transcript_source = "whisper"
    c.status = "transcribed"
    audit(db, c.clinician, "transcribe", "consultation", c.id, stt.stt_engine())
    db.commit()
    return consultation_out(c, full=True)


@app.put("/api/consultations/{cid}/transcript")
def save_transcript(cid: int, body: TranscriptIn, db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status in ("approved", "rejected"):
        raise HTTPException(409, "This consultation is closed.")
    if not body.text.strip():
        raise HTTPException(422, "Transcript is empty.")
    if c.transcript_original is None:
        # No audio transcription: this text IS the original.
        c.transcript_original = body.text
        c.transcript_source = body.source or "typed"
        action = "enter_transcript"
    else:
        # Original stays untouched; corrections are stored separately.
        c.transcript_edited = None if body.text == c.transcript_original else body.text
        action = "edit_transcript"
    if c.status == "created":
        c.status = "transcribed"
    audit(db, body.actor, action, "consultation", c.id)
    db.commit()
    return consultation_out(c, full=True)


@app.post("/api/consultations/{cid}/draft", dependencies=[Depends(limit_draft)])
def draft_note(cid: int, body: ActorIn, db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status in ("approved", "rejected"):
        raise HTTPException(409, "This consultation is closed.")
    if not c.transcript.strip():
        raise HTTPException(422, "Add a transcript before generating a draft.")
    try:
        draft = ai.generate_draft(c.transcript, c.language)
    except ai.AIUnavailable as e:
        raise HTTPException(503, str(e))
    content = ai.build_note_content(draft, c.transcript)
    content["banner"] = AI_BANNER
    refresh_alerts(content, c)
    db.add(NoteVersion(consultation_id=c.id, version=next_version(c), kind="ai_draft", author="AI", content=content))
    c.status = "drafted"
    audit(db, body.actor, "generate_draft", "consultation", c.id, ai.MODEL)
    db.commit()
    db.refresh(c)
    return consultation_out(c, full=True)


@app.put("/api/consultations/{cid}/note")
def save_note(cid: int, body: NoteIn, db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status != "drafted":
        raise HTTPException(409, "Only a draft awaiting review can be edited.")
    content = copy.deepcopy(body.content)
    if "sections" not in content:
        raise HTTPException(422, "Note content is missing sections.")
    for key, items in content["sections"].items():
        content["sections"][key] = [it for it in items if str(it.get("text", "")).strip()]
    content["banner"] = AI_BANNER
    refresh_alerts(content, c)
    db.add(NoteVersion(consultation_id=c.id, version=next_version(c), kind="clinician_edit",
                       author=body.actor, content=content))
    audit(db, body.actor, "edit_note", "consultation", c.id)
    db.commit()
    db.refresh(c)
    return consultation_out(c, full=True)


@app.post("/api/consultations/{cid}/approve")
def approve(cid: int, body: ActorIn, db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status != "drafted" or not c.note_versions:
        raise HTTPException(409, "There is no draft awaiting approval.")
    latest = c.note_versions[-1].content
    blocking = [
        it["text"] for items in latest["sections"].values() for it in items
        if it.get("origin") == "ai" and it.get("verification") == "not_found" and not it.get("clinician_confirmed")
    ]
    if blocking:
        raise HTTPException(
            409, f"{len(blocking)} item(s) are not supported by the transcript. Edit, confirm or delete them first."
        )
    content = copy.deepcopy(latest)
    content["banner"] = f"APPROVED BY {body.actor.upper()}"
    now = datetime.now()
    db.add(NoteVersion(consultation_id=c.id, version=next_version(c), kind="approved", author=body.actor,
                       content=content))
    c.status, c.approved_at, c.approved_by = "approved", now, body.actor
    for it in content["sections"].get("investigations_ordered", []):
        db.add(Investigation(patient_id=c.patient_id, consultation_id=c.id, test_name=it["text"],
                             ordered_by=body.actor, requested_at=now, updated_at=now))
    audit(db, body.actor, "approve_note", "consultation", c.id)
    db.commit()
    db.refresh(c)
    return consultation_out(c, full=True)


@app.post("/api/consultations/{cid}/reject")
def reject(cid: int, body: ActorIn, db: Session = Depends(get_db)):
    c = get_consultation(db, cid)
    if c.status != "drafted":
        raise HTTPException(409, "There is no draft to reject.")
    c.status = "transcribed"  # back to transcript stage; the doctor can regenerate or write manually
    audit(db, body.actor, "reject_draft", "consultation", c.id, body.reason)
    db.commit()
    return consultation_out(c, full=True)


@app.get("/api/consultations/{cid}/audit")
def consultation_audit(cid: int, db: Session = Depends(get_db)):
    rows = db.scalars(select(AuditLog).where(AuditLog.entity == "consultation", AuditLog.entity_id == cid)
                      .order_by(AuditLog.at)).all()
    return [{"at": r.at.isoformat(timespec="seconds"), "actor": r.actor, "action": r.action, "detail": r.detail}
            for r in rows]


# ---------- Investigations ----------

class InvestigationUpdate(BaseModel):
    status: str
    result: str | None = None
    actor: str


INV_STATUSES = ("requested", "awaiting_sample", "sample_collected", "processing", "completed",
                "result_available", "reviewed", "cancelled")


@app.get("/api/investigations")
def list_investigations(db: Session = Depends(get_db)):
    rows = db.scalars(select(Investigation).order_by(Investigation.requested_at.desc())).all()
    return [investigation_out(i) for i in rows]


@app.patch("/api/investigations/{iid}")
def update_investigation(iid: int, body: InvestigationUpdate, db: Session = Depends(get_db)):
    i = db.get(Investigation, iid)
    if not i:
        raise HTTPException(404, "Investigation not found")
    if body.status not in INV_STATUSES:
        raise HTTPException(422, f"Status must be one of {INV_STATUSES}")
    if body.status == "result_available" and not (body.result or i.result):
        raise HTTPException(422, "Enter the result before marking it available.")
    i.status = body.status
    if body.result is not None:
        i.result = body.result
    i.updated_at = datetime.now()
    audit(db, body.actor, f"investigation_{body.status}", "investigation", i.id)
    db.commit()
    return investigation_out(i)

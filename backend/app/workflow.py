"""Front-desk workflows: appointments/booking, health-camp referrals, follow-ups, work queue."""

from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from .audit import audit
from .db import get_db
from .models import Appointment, ContactAttempt, FollowUp, Investigation, Patient, Referral

router = APIRouter(prefix="/api")

# ---------- Department schedule ----------

DEPARTMENTS: dict[str, int] = {  # name -> slot length (minutes)
    "General OPD": 15,
    "Diabetes Clinic": 20,
    "Eye Clinic": 20,
    "Maternal & Child Health": 20,
    "Cardiology": 30,
    "Dental": 30,
}
SESSIONS_WEEKDAY = [(time(8, 0), time(13, 0)), (time(14, 0), time(17, 0))]
SESSIONS_SATURDAY = [(time(8, 0), time(13, 0))]
BOOKED = ("confirmed", "attended", "no_show")


def day_slots(department: str, d: date) -> list[datetime]:
    if department not in DEPARTMENTS:
        raise HTTPException(422, f"Unknown department {department}")
    if d.weekday() == 6:
        return []
    step = timedelta(minutes=DEPARTMENTS[department])
    out = []
    for start, end in SESSIONS_SATURDAY if d.weekday() == 5 else SESSIONS_WEEKDAY:
        t = datetime.combine(d, start)
        while t + step <= datetime.combine(d, end):
            out.append(t)
            t += step
    return out


def check_slot(db: Session, department: str, slot: datetime, exclude_id: int | None = None):
    slot = slot.replace(second=0, microsecond=0, tzinfo=None)
    if slot not in day_slots(department, slot.date()):
        raise HTTPException(422, "That time is not a valid slot for this department.")
    if slot < datetime.now():
        raise HTTPException(422, "That slot is in the past.")
    stmt = select(Appointment).where(Appointment.department == department, Appointment.slot_start == slot,
                                     Appointment.status.in_(BOOKED))
    clash = db.scalar(stmt)
    if clash and clash.id != exclude_id:
        raise HTTPException(409, f"Slot already booked for {clash.requester_name}. Choose another slot.")
    return slot


# ---------- Serializers ----------

DEPT_SW = {
    "General OPD": "Kliniki ya Jumla (OPD)", "Diabetes Clinic": "Kliniki ya Kisukari", "Eye Clinic": "Kliniki ya Macho",
    "Maternal & Child Health": "Kliniki ya Mama na Mtoto", "Cardiology": "Kliniki ya Moyo", "Dental": "Kliniki ya Meno",
}


def confirmation_message(a: Appointment) -> str | None:
    if a.status != "confirmed" or not a.slot_start:
        return None
    when_en = a.slot_start.strftime("%A %d %B %Y at %H:%M")
    when_sw = a.slot_start.strftime("%d/%m/%Y saa %H:%M")
    if a.language == "sw":
        return (f"Habari {a.requester_name}, miadi yako katika {DEPT_SW.get(a.department, a.department)} "
                f"imethibitishwa tarehe {when_sw}. Tafadhali fika dakika 15 mapema. "
                "- Guru Nanak Ramgarhia Sikh Hospital")
    return (f"Hello {a.requester_name}, your {a.department} appointment is confirmed for {when_en}. "
            "Please arrive 15 minutes early. - Guru Nanak Ramgarhia Sikh Hospital")


def appointment_out(a: Appointment) -> dict:
    return {
        "id": a.id, "patient_id": a.patient_id, "patient_mrn": a.patient.mrn if a.patient else None,
        "requester_name": a.requester_name, "requester_phone": a.requester_phone, "department": a.department,
        "appointment_type": a.appointment_type, "channel": a.channel, "language": a.language,
        "request_notes": a.request_notes,
        "preferred_date": a.preferred_date.isoformat() if a.preferred_date else None,
        "slot_start": a.slot_start.isoformat(timespec="minutes") if a.slot_start else None,
        "status": a.status, "referral_id": a.referral_id, "handled_by": a.handled_by,
        "created_at": a.created_at.isoformat(timespec="minutes"),
        "waiting_hours": round((datetime.now() - a.created_at).total_seconds() / 3600, 1)
        if a.status == "requested" else None,
        "confirmation_message": confirmation_message(a),
    }


DUE_DAYS = {"urgent": 2, "soon": 7, "routine": 14}
REF_OUTSTANDING = ("newly_referred", "awaiting_contact", "contact_attempted", "contacted")


def referral_due(r: Referral) -> date:
    return r.screened_on + timedelta(days=DUE_DAYS.get(r.priority, 14))


def referral_out(r: Referral, full: bool = False, db: Session | None = None) -> dict:
    d = {
        "id": r.id, "patient_id": r.patient_id, "full_name": r.full_name, "phone": r.phone, "age": r.age,
        "sex": r.sex, "location": r.location, "campaign": r.campaign, "screened_on": r.screened_on.isoformat(),
        "reason": r.reason, "destination": r.destination, "priority": r.priority,
        "assigned_officer": r.assigned_officer, "status": r.status, "close_reason": r.close_reason,
        "due_by": referral_due(r).isoformat(),
        "overdue": r.status in REF_OUTSTANDING and date.today() > referral_due(r),
        "attempt_count": len(r.attempts),
        "last_attempt": r.attempts[0].at.isoformat(timespec="minutes") if r.attempts else None,
    }
    if full and db is not None:
        d["attempts"] = [{"at": x.at.isoformat(timespec="minutes"), "by": x.by, "outcome": x.outcome,
                          "notes": x.notes} for x in r.attempts]
        appts = db.scalars(select(Appointment).where(Appointment.referral_id == r.id)
                           .order_by(Appointment.created_at.desc())).all()
        d["appointments"] = [appointment_out(a) for a in appts]
    return d


def followup_out(f: FollowUp) -> dict:
    return {
        "id": f.id, "patient_id": f.patient_id, "patient_name": f.patient.full_name if f.patient else None,
        "source_type": f.source_type, "source_id": f.source_id, "action": f.action,
        "due_date": f.due_date.isoformat(), "assigned_to": f.assigned_to, "status": f.status, "notes": f.notes,
        "created_by": f.created_by, "created_at": f.created_at.isoformat(timespec="minutes"),
        "completed_at": f.completed_at.isoformat(timespec="minutes") if f.completed_at else None,
        "completed_by": f.completed_by,
        "overdue": f.status == "open" and f.due_date < date.today(),
    }


# ---------- Appointments ----------

@router.get("/departments")
def departments():
    return [{"name": k, "slot_minutes": v} for k, v in DEPARTMENTS.items()]


@router.get("/slots")
def slots(department: str, day: date, db: Session = Depends(get_db)):
    taken = {
        a.slot_start: a for a in db.scalars(
            select(Appointment).where(Appointment.department == department, Appointment.status.in_(BOOKED),
                                      Appointment.slot_start >= datetime.combine(day, time.min),
                                      Appointment.slot_start < datetime.combine(day + timedelta(days=1), time.min))
        ).all()
    }
    now = datetime.now()
    return [
        {"start": s.isoformat(timespec="minutes"), "past": s < now,
         "appointment": appointment_out(taken[s]) if s in taken else None}
        for s in day_slots(department, day)
    ]


class AppointmentIn(BaseModel):
    patient_id: int | None = None
    requester_name: str | None = None
    requester_phone: str | None = None
    department: str
    appointment_type: str = "New visit"
    channel: str = "phone"
    language: str = "en"
    request_notes: str | None = None
    preferred_date: date | None = None
    actor: str


class SlotIn(BaseModel):
    slot_start: datetime
    actor: str


class StatusIn(BaseModel):
    status: str
    actor: str
    reason: str | None = None


@router.get("/appointments")
def list_appointments(status: str | None = None, day: date | None = None, department: str | None = None,
                      db: Session = Depends(get_db)):
    stmt = select(Appointment)
    if status:
        stmt = stmt.where(Appointment.status.in_(status.split(",")))
    if department:
        stmt = stmt.where(Appointment.department == department)
    if day:
        stmt = stmt.where(Appointment.slot_start >= datetime.combine(day, time.min),
                          Appointment.slot_start < datetime.combine(day + timedelta(days=1), time.min))
    stmt = stmt.order_by(Appointment.slot_start.is_(None).desc(), Appointment.slot_start, Appointment.created_at)
    return [appointment_out(a) for a in db.scalars(stmt).all()]


@router.post("/appointments", status_code=201)
def create_appointment(body: AppointmentIn, db: Session = Depends(get_db)):
    if body.department not in DEPARTMENTS:
        raise HTTPException(422, "Choose a valid department.")
    if body.channel not in ("phone", "online", "walk_in", "referral"):
        raise HTTPException(422, "Invalid channel.")
    if body.language not in ("en", "sw"):
        raise HTTPException(422, "Language must be en or sw.")
    name, phone = body.requester_name, body.requester_phone
    if body.patient_id:
        p = db.get(Patient, body.patient_id)
        if not p:
            raise HTTPException(404, "Patient not found")
        name, phone = name or p.full_name, phone or p.phone
    if not (name or "").strip():
        raise HTTPException(422, "Enter the caller's name or select a registered patient.")
    a = Appointment(**body.model_dump(exclude={"actor", "requester_name", "requester_phone"}),
                    requester_name=name.strip(), requester_phone=phone)
    db.add(a)
    db.flush()
    audit(db, body.actor, "booking_request", "appointment", a.id, f"{body.channel}/{body.language}")
    db.commit()
    return appointment_out(a)


def _get_appt(db: Session, aid: int) -> Appointment:
    a = db.get(Appointment, aid)
    if not a:
        raise HTTPException(404, "Appointment not found")
    return a


@router.post("/appointments/{aid}/confirm")
def confirm_appointment(aid: int, body: SlotIn, db: Session = Depends(get_db)):
    a = _get_appt(db, aid)
    if a.status != "requested":
        raise HTTPException(409, "Only pending requests can be confirmed.")
    a.slot_start = check_slot(db, a.department, body.slot_start)
    a.status, a.handled_by, a.updated_at = "confirmed", body.actor, datetime.now()
    if a.referral_id:
        r = db.get(Referral, a.referral_id)
        if r and r.status in REF_OUTSTANDING:
            r.status, r.updated_at = "appointment_booked", datetime.now()
    audit(db, body.actor, "confirm_appointment", "appointment", a.id, a.slot_start.isoformat(timespec="minutes"))
    db.commit()
    return appointment_out(a)


@router.post("/appointments/{aid}/reschedule")
def reschedule_appointment(aid: int, body: SlotIn, db: Session = Depends(get_db)):
    a = _get_appt(db, aid)
    if a.status != "confirmed":
        raise HTTPException(409, "Only confirmed appointments can be rescheduled.")
    old = a.slot_start
    a.slot_start = check_slot(db, a.department, body.slot_start, exclude_id=a.id)
    a.handled_by, a.updated_at = body.actor, datetime.now()
    audit(db, body.actor, "reschedule_appointment", "appointment", a.id,
          f"{old:%Y-%m-%d %H:%M} -> {a.slot_start:%Y-%m-%d %H:%M}")
    db.commit()
    return appointment_out(a)


APPT_TRANSITIONS = {
    "requested": ("rejected", "cancelled"),
    "confirmed": ("cancelled", "attended", "no_show"),
}


@router.post("/appointments/{aid}/status")
def set_appointment_status(aid: int, body: StatusIn, db: Session = Depends(get_db)):
    a = _get_appt(db, aid)
    if body.status not in APPT_TRANSITIONS.get(a.status, ()):
        raise HTTPException(409, f"Cannot change a {a.status} appointment to {body.status}.")
    if body.status in ("rejected", "cancelled") and not (body.reason or "").strip():
        raise HTTPException(422, "Give a reason.")
    a.status, a.handled_by, a.updated_at = body.status, body.actor, datetime.now()
    if a.referral_id:
        r = db.get(Referral, a.referral_id)
        if r and body.status == "attended":
            r.status = "attended"  # not closed: outreach decides whether follow-up is needed
        elif r and body.status in ("cancelled", "rejected", "no_show") and r.status == "appointment_booked":
            r.status = "contacted"  # back in the outstanding list
        if r:
            r.updated_at = datetime.now()
    audit(db, body.actor, f"appointment_{body.status}", "appointment", a.id, body.reason)
    db.commit()
    return appointment_out(a)


# ---------- Referrals ----------

class ReferralIn(BaseModel):
    full_name: str
    phone: str | None = None
    age: int | None = None
    sex: str | None = None
    location: str | None = None
    campaign: str
    screened_on: date
    reason: str
    destination: str
    priority: str = "routine"
    assigned_officer: str | None = None
    patient_id: int | None = None
    actor: str


class AttemptIn(BaseModel):
    outcome: str
    notes: str | None = None
    actor: str


class ReferralUpdate(BaseModel):
    status: str | None = None
    priority: str | None = None
    assigned_officer: str | None = None
    close_reason: str | None = None
    actor: str


class BookIn(BaseModel):
    slot_start: datetime
    department: str | None = None
    appointment_type: str = "Referral from health camp"
    language: str = "en"
    actor: str


REF_STATUSES = ("newly_referred", "awaiting_contact", "contact_attempted", "contacted", "appointment_booked",
                "attended", "follow_up_required", "closed")


def _get_ref(db: Session, rid: int) -> Referral:
    r = db.get(Referral, rid)
    if not r:
        raise HTTPException(404, "Referral not found")
    return r


@router.get("/referrals")
def list_referrals(view: str = "outstanding", db: Session = Depends(get_db)):
    rows = db.scalars(select(Referral).order_by(Referral.screened_on.desc(), Referral.id.desc())).all()
    out = [referral_out(r) for r in rows]
    if view == "outstanding":
        out = [r for r in out if r["status"] in REF_OUTSTANDING]
    elif view == "overdue":
        out = [r for r in out if r["overdue"]]
    elif view == "booked":
        out = [r for r in out if r["status"] in ("appointment_booked", "attended", "follow_up_required")]
    elif view == "closed":
        out = [r for r in out if r["status"] == "closed"]
    return out


@router.get("/referrals/campaigns")
def campaigns(db: Session = Depends(get_db)):
    rows = db.scalars(select(Referral)).all()
    stats: dict[str, dict] = {}
    for r in rows:
        s = stats.setdefault(r.campaign, {"campaign": r.campaign, "total": 0, "waiting": 0, "booked": 0,
                                          "attended": 0, "closed": 0, "overdue": 0})
        s["total"] += 1
        if r.status in REF_OUTSTANDING:
            s["waiting"] += 1
        if r.status == "appointment_booked":
            s["booked"] += 1
        if r.status in ("attended", "follow_up_required"):
            s["attended"] += 1
        if r.status == "closed":
            s["closed"] += 1
        if r.status in REF_OUTSTANDING and date.today() > referral_due(r):
            s["overdue"] += 1
    return list(stats.values())


@router.post("/referrals", status_code=201)
def create_referral(body: ReferralIn, db: Session = Depends(get_db)):
    if body.priority not in DUE_DAYS:
        raise HTTPException(422, "Priority must be routine, soon or urgent.")
    if not body.full_name.strip() or not body.reason.strip():
        raise HTTPException(422, "Name and reason for referral are required.")
    r = Referral(**body.model_dump(exclude={"actor"}),
                 status="awaiting_contact" if body.assigned_officer else "newly_referred")
    db.add(r)
    db.flush()
    audit(db, body.actor, "create_referral", "referral", r.id, body.campaign)
    db.commit()
    return referral_out(r)


@router.get("/referrals/{rid}")
def get_referral(rid: int, db: Session = Depends(get_db)):
    return referral_out(_get_ref(db, rid), full=True, db=db)


@router.post("/referrals/{rid}/attempts")
def add_attempt(rid: int, body: AttemptIn, db: Session = Depends(get_db)):
    r = _get_ref(db, rid)
    if body.outcome not in ("no_answer", "wrong_number", "call_back", "reached"):
        raise HTTPException(422, "Invalid outcome.")
    if r.status == "closed":
        raise HTTPException(409, "This referral is closed.")
    db.add(ContactAttempt(referral_id=r.id, by=body.actor, outcome=body.outcome, notes=body.notes))
    if r.status in ("newly_referred", "awaiting_contact", "contact_attempted", "contacted"):
        # Being reached does NOT close a referral; it stays outstanding until booked/closed.
        r.status = "contacted" if body.outcome == "reached" else (
            "contacted" if r.status == "contacted" else "contact_attempted")
    r.updated_at = datetime.now()
    audit(db, body.actor, "contact_attempt", "referral", r.id, body.outcome)
    db.commit()
    db.refresh(r)
    return referral_out(r, full=True, db=db)


@router.patch("/referrals/{rid}")
def update_referral(rid: int, body: ReferralUpdate, db: Session = Depends(get_db)):
    r = _get_ref(db, rid)
    if body.status:
        if body.status not in REF_STATUSES:
            raise HTTPException(422, "Invalid status.")
        if body.status == "closed" and not (body.close_reason or "").strip():
            raise HTTPException(422, "Give a reason for closing this referral.")
        r.status = body.status
        if body.status == "closed":
            r.close_reason = body.close_reason
    if body.priority:
        if body.priority not in DUE_DAYS:
            raise HTTPException(422, "Invalid priority.")
        r.priority = body.priority
    if body.assigned_officer is not None:
        r.assigned_officer = body.assigned_officer or None
        if r.assigned_officer and r.status == "newly_referred":
            r.status = "awaiting_contact"
    r.updated_at = datetime.now()
    audit(db, body.actor, "update_referral", "referral", r.id,
          ", ".join(f"{k}={v}" for k, v in body.model_dump(exclude={"actor"}).items() if v))
    db.commit()
    db.refresh(r)
    return referral_out(r, full=True, db=db)


class ActorOnly(BaseModel):
    actor: str


@router.post("/referrals/{rid}/register")
def register_from_referral(rid: int, body: ActorOnly, db: Session = Depends(get_db)):
    r = _get_ref(db, rid)
    if r.patient_id:
        raise HTTPException(409, "Already linked to a patient record.")
    from sqlalchemy import func

    n = (db.scalar(select(func.max(Patient.id))) or 0) + 1
    dob = date(date.today().year - r.age, 1, 1) if r.age else None
    p = Patient(mrn=f"T2C-{n:04d}", full_name=r.full_name, phone=r.phone, sex=r.sex, date_of_birth=dob,
                allergies=[], conditions=[], medications=[])
    db.add(p)
    db.flush()
    r.patient_id = p.id
    # Link any appointments already booked for this referral.
    for a in db.scalars(select(Appointment).where(Appointment.referral_id == r.id)).all():
        a.patient_id = p.id
    audit(db, body.actor, "register_patient", "patient", p.id, f"from referral {r.id} (DOB estimated from age)")
    db.commit()
    db.refresh(r)
    return referral_out(r, full=True, db=db)


@router.post("/referrals/{rid}/book")
def book_from_referral(rid: int, body: BookIn, db: Session = Depends(get_db)):
    r = _get_ref(db, rid)
    if r.status not in REF_OUTSTANDING + ("follow_up_required",):
        raise HTTPException(409, f"Cannot book a referral that is {r.status.replace('_', ' ')}.")
    dept = body.department or r.destination
    slot = check_slot(db, dept, body.slot_start)
    a = Appointment(patient_id=r.patient_id, requester_name=r.full_name, requester_phone=r.phone, department=dept,
                    appointment_type=body.appointment_type, channel="referral", language=body.language,
                    request_notes=f"Health camp referral: {r.reason}", slot_start=slot, status="confirmed",
                    referral_id=r.id, handled_by=body.actor)
    db.add(a)
    r.status, r.updated_at = "appointment_booked", datetime.now()
    db.flush()
    audit(db, body.actor, "book_from_referral", "referral", r.id, f"appointment {a.id}")
    db.commit()
    db.refresh(r)
    return referral_out(r, full=True, db=db)


# ---------- Follow-ups ----------

class FollowUpIn(BaseModel):
    patient_id: int | None = None
    source_type: str = "manual"
    source_id: int | None = None
    action: str
    due_date: date
    assigned_to: str
    notes: str | None = None
    actor: str


class FollowUpUpdate(BaseModel):
    status: str | None = None
    notes: str | None = None
    due_date: date | None = None
    assigned_to: str | None = None
    actor: str


@router.get("/followups")
def list_followups(status: str = "open", db: Session = Depends(get_db)):
    stmt = select(FollowUp).order_by(FollowUp.due_date)
    if status != "all":
        stmt = stmt.where(FollowUp.status == status)
    return [followup_out(f) for f in db.scalars(stmt).all()]


@router.post("/followups", status_code=201)
def create_followup(body: FollowUpIn, db: Session = Depends(get_db)):
    if not body.action.strip() or not body.assigned_to.strip():
        raise HTTPException(422, "Action and responsible staff member are required.")
    f = FollowUp(**body.model_dump(exclude={"actor"}), created_by=body.actor)
    db.add(f)
    db.flush()
    audit(db, body.actor, "create_followup", "followup", f.id, body.action)
    db.commit()
    return followup_out(f)


@router.patch("/followups/{fid}")
def update_followup(fid: int, body: FollowUpUpdate, db: Session = Depends(get_db)):
    f = db.get(FollowUp, fid)
    if not f:
        raise HTTPException(404, "Follow-up not found")
    if body.status:
        if body.status not in ("open", "done", "cancelled"):
            raise HTTPException(422, "Invalid status.")
        f.status = body.status
        if body.status == "done":
            f.completed_at, f.completed_by = datetime.now(), body.actor
    if body.notes is not None:
        f.notes = body.notes
    if body.due_date:
        f.due_date = body.due_date
    if body.assigned_to:
        f.assigned_to = body.assigned_to
    audit(db, body.actor, f"followup_{body.status or 'update'}", "followup", f.id)
    db.commit()
    return followup_out(f)


# ---------- Unified work queue ----------

@router.get("/worklist")
def worklist(db: Session = Depends(get_db)):
    today = date.today()
    items: list[dict] = []
    for f in db.scalars(select(FollowUp).where(FollowUp.status == "open")).all():
        items.append({"kind": "followup", "id": f.id, "title": f.action,
                      "patient_name": f.patient.full_name if f.patient else None, "patient_id": f.patient_id,
                      "due": f.due_date.isoformat(), "overdue": f.due_date < today, "responsible": f.assigned_to,
                      "link": "/followups"})
    for a in db.scalars(select(Appointment).where(Appointment.status == "requested")).all():
        due = (a.created_at + timedelta(days=1)).date()
        items.append({"kind": "booking", "id": a.id, "title": f"Confirm booking request - {a.department}",
                      "patient_name": a.requester_name, "patient_id": a.patient_id, "due": due.isoformat(),
                      "overdue": due < today, "responsible": "Reception", "link": "/appointments"})
    for r in db.scalars(select(Referral).where(Referral.status.in_(REF_OUTSTANDING))).all():
        due = referral_due(r)
        items.append({"kind": "referral", "id": r.id,
                      "title": f"Contact and book camp referral ({r.priority}) - {r.reason}",
                      "patient_name": r.full_name, "patient_id": r.patient_id, "due": due.isoformat(),
                      "overdue": due < today, "responsible": r.assigned_officer or "Unassigned",
                      "link": f"/referrals?open={r.id}"})
    for i in db.scalars(select(Investigation).where(
            Investigation.status.in_(("requested", "awaiting_sample", "sample_collected", "processing",
                                      "completed", "result_available")))).all():
        if i.status == "result_available":
            items.append({"kind": "result", "id": i.id, "title": f"Review result: {i.test_name}",
                          "patient_name": i.patient.full_name, "patient_id": i.patient_id,
                          "due": i.updated_at.date().isoformat(), "overdue": False, "responsible": i.ordered_by,
                          "link": "/investigations"})
        else:
            due = (i.requested_at + timedelta(days=3)).date()
            if due <= today:
                items.append({"kind": "investigation", "id": i.id,
                              "title": f"Chase {i.test_name} ({i.status.replace('_', ' ')})",
                              "patient_name": i.patient.full_name, "patient_id": i.patient_id,
                              "due": due.isoformat(), "overdue": due < today, "responsible": "Laboratory",
                              "link": "/investigations"})
    items.sort(key=lambda x: (not x["overdue"], x["due"]))
    return items

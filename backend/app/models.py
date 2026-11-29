from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now() -> datetime:
    return datetime.now()


class Patient(Base):
    __tablename__ = "patients"

    id: Mapped[int] = mapped_column(primary_key=True)
    mrn: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), index=True)
    date_of_birth: Mapped[date | None] = mapped_column(Date)
    sex: Mapped[str | None] = mapped_column(String(10))
    phone: Mapped[str | None] = mapped_column(String(30))
    emergency_contact: Mapped[str | None] = mapped_column(String(120))
    allergies: Mapped[list] = mapped_column(JSON, default=list)
    conditions: Mapped[list] = mapped_column(JSON, default=list)
    medications: Mapped[list] = mapped_column(JSON, default=list)
    registered_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    consultations: Mapped[list["Consultation"]] = relationship(
        back_populates="patient", order_by="desc(Consultation.created_at)"
    )
    investigations: Mapped[list["Investigation"]] = relationship(
        back_populates="patient", order_by="desc(Investigation.requested_at)"
    )


class Consultation(Base):
    """One clinical encounter. Status flow:
    created -> transcribed -> drafted -> approved | rejected
    """

    __tablename__ = "consultations"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    clinician: Mapped[str] = mapped_column(String(120))
    language: Mapped[str] = mapped_column(String(10), default="en")  # en | sw | mixed
    status: Mapped[str] = mapped_column(String(20), default="created")
    consent_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime)
    audio_path: Mapped[str | None] = mapped_column(String(255))
    transcript_source: Mapped[str | None] = mapped_column(String(30))  # whisper | typed | sample
    transcript_original: Mapped[str | None] = mapped_column(Text)
    transcript_segments: Mapped[list | None] = mapped_column(JSON)  # [{start,end,text,low_confidence}]
    transcript_edited: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime)
    approved_by: Mapped[str | None] = mapped_column(String(120))

    patient: Mapped[Patient] = relationship(back_populates="consultations")
    note_versions: Mapped[list["NoteVersion"]] = relationship(
        back_populates="consultation", order_by="NoteVersion.version"
    )

    @property
    def transcript(self) -> str:
        return self.transcript_edited or self.transcript_original or ""


class NoteVersion(Base):
    """Every draft, edit and approval is a new immutable row (version history)."""

    __tablename__ = "note_versions"

    id: Mapped[int] = mapped_column(primary_key=True)
    consultation_id: Mapped[int] = mapped_column(ForeignKey("consultations.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(20))  # ai_draft | clinician_edit | approved | rejected
    author: Mapped[str] = mapped_column(String(120))
    content: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    consultation: Mapped[Consultation] = relationship(back_populates="note_versions")


class Investigation(Base):
    __tablename__ = "investigations"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int] = mapped_column(ForeignKey("patients.id"), index=True)
    consultation_id: Mapped[int | None] = mapped_column(ForeignKey("consultations.id"))
    test_name: Mapped[str] = mapped_column(String(120))
    ordered_by: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(20), default="requested")
    requested_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    result: Mapped[str | None] = mapped_column(Text)

    patient: Mapped[Patient] = relationship(back_populates="investigations")


class Appointment(Base):
    """A booking request and, once staff confirm it, a booked slot.
    Status: requested -> confirmed -> attended | no_show ; or rejected | cancelled
    """

    __tablename__ = "appointments"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"), index=True)
    requester_name: Mapped[str] = mapped_column(String(120))
    requester_phone: Mapped[str | None] = mapped_column(String(30))
    department: Mapped[str] = mapped_column(String(60), index=True)
    appointment_type: Mapped[str] = mapped_column(String(60), default="New visit")
    channel: Mapped[str] = mapped_column(String(20), default="phone")  # phone | online | walk_in | referral
    language: Mapped[str] = mapped_column(String(10), default="en")  # en | sw
    request_notes: Mapped[str | None] = mapped_column(Text)
    preferred_date: Mapped[date | None] = mapped_column(Date)
    slot_start: Mapped[datetime | None] = mapped_column(DateTime, index=True)
    status: Mapped[str] = mapped_column(String(20), default="requested", index=True)
    referral_id: Mapped[int | None] = mapped_column(ForeignKey("referrals.id"))
    handled_by: Mapped[str | None] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    patient: Mapped[Patient | None] = relationship()


class Referral(Base):
    """A person referred at a community health camp.
    Status: newly_referred -> awaiting_contact -> contact_attempted -> contacted
            -> appointment_booked -> attended -> follow_up_required | closed
    Closing is always a deliberate staff action.
    """

    __tablename__ = "referrals"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"), index=True)
    full_name: Mapped[str] = mapped_column(String(120))
    phone: Mapped[str | None] = mapped_column(String(30))
    age: Mapped[int | None] = mapped_column(Integer)
    sex: Mapped[str | None] = mapped_column(String(10))
    location: Mapped[str | None] = mapped_column(String(120))
    campaign: Mapped[str] = mapped_column(String(120))
    screened_on: Mapped[date] = mapped_column(Date)
    reason: Mapped[str] = mapped_column(Text)
    destination: Mapped[str] = mapped_column(String(60))
    priority: Mapped[str] = mapped_column(String(10), default="routine")  # routine | soon | urgent
    assigned_officer: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(25), default="newly_referred", index=True)
    close_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)

    attempts: Mapped[list["ContactAttempt"]] = relationship(
        back_populates="referral", order_by="desc(ContactAttempt.at)"
    )


class ContactAttempt(Base):
    __tablename__ = "contact_attempts"

    id: Mapped[int] = mapped_column(primary_key=True)
    referral_id: Mapped[int] = mapped_column(ForeignKey("referrals.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=now)
    by: Mapped[str] = mapped_column(String(120))
    outcome: Mapped[str] = mapped_column(String(20))  # no_answer | wrong_number | call_back | reached
    notes: Mapped[str | None] = mapped_column(Text)

    referral: Mapped[Referral] = relationship(back_populates="attempts")


class FollowUp(Base):
    """A follow-up action owned by a named staff member."""

    __tablename__ = "followups"

    id: Mapped[int] = mapped_column(primary_key=True)
    patient_id: Mapped[int | None] = mapped_column(ForeignKey("patients.id"), index=True)
    source_type: Mapped[str] = mapped_column(String(20), default="manual")  # consultation | referral | investigation | manual
    source_id: Mapped[int | None] = mapped_column(Integer)
    action: Mapped[str] = mapped_column(Text)
    due_date: Mapped[date] = mapped_column(Date)
    assigned_to: Mapped[str] = mapped_column(String(120))
    status: Mapped[str] = mapped_column(String(15), default="open")  # open | done | cancelled
    notes: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime)
    completed_by: Mapped[str | None] = mapped_column(String(120))

    patient: Mapped[Patient | None] = relationship()


class AuditLog(Base):
    __tablename__ = "audit_log"

    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    actor: Mapped[str] = mapped_column(String(120))
    action: Mapped[str] = mapped_column(String(60))
    entity: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[int] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(Text)

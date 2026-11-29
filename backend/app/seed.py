"""Fictional seed data. No real patients."""

from datetime import date, datetime, timedelta

from sqlalchemy import select

from .models import Investigation, Patient

PATIENTS = [
    dict(full_name="Wanjiru Kamau", date_of_birth=date(1987, 3, 14), sex="F", phone="0712 000 101",
         emergency_contact="Peter Kamau (husband) 0712 000 102", allergies=["Penicillin"],
         conditions=["Asthma"], medications=["Salbutamol inhaler PRN"]),
    dict(full_name="Baraka Otieno", date_of_birth=date(1962, 8, 2), sex="M", phone="0722 000 201",
         emergency_contact="Akinyi Otieno (daughter) 0722 000 202", allergies=[],
         conditions=["Type 2 diabetes", "Hypertension"], medications=["Metformin 500mg BD", "Amlodipine 5mg OD"]),
    dict(full_name="Harjit Singh Bhamra", date_of_birth=date(1955, 11, 23), sex="M", phone="0733 000 301",
         emergency_contact="Gurpreet Kaur (wife) 0733 000 302", allergies=["Sulfa"],
         conditions=["Atrial fibrillation"], medications=["Warfarin"]),
    dict(full_name="Amina Hassan Ali", date_of_birth=date(1994, 5, 9), sex="F", phone="0744 000 401",
         emergency_contact="Hassan Ali (father) 0744 000 402", allergies=[],
         conditions=[], medications=[]),
    dict(full_name="Kipchoge Langat", date_of_birth=date(2015, 1, 30), sex="M", phone="0755 000 501",
         emergency_contact="Chebet Langat (mother) 0755 000 501", allergies=["NSAIDs"],
         conditions=["Sickle cell disease"], medications=["Folic acid 5mg OD"]),
    dict(full_name="Grace Achieng Odhiambo", date_of_birth=date(1979, 7, 18), sex="F", phone="0766 000 601",
         emergency_contact="Tom Odhiambo (brother) 0766 000 602", allergies=[],
         conditions=["HIV - on ART"], medications=["TLD 1 tab OD"]),
]

SAMPLES = [
    {
        "id": "en-cough",
        "title": "English - cough and fever (Wanjiru Kamau)",
        "language": "en",
        "suggested_patient": "Wanjiru Kamau",
        "text": """Doctor: Good morning, Wanjiru. What brings you in today?
Patient: Good morning, daktari. I've had a bad cough and fever for about five days now.
Doctor: Is the cough producing anything?
Patient: Yes, yellow phlegm, especially in the morning.
Doctor: Any chest pain or difficulty breathing?
Patient: I get some chest pain when I cough hard, but no difficulty breathing.
Doctor: Have you had any blood in the phlegm?
Patient: No, no blood.
Doctor: Are you taking anything for it?
Patient: Just paracetamol, and my inhaler a bit more than usual.
Doctor: When exactly did the fever start?
Patient: I think it started three days ago, actually.
Doctor: Okay. Let me examine you. Your temperature is 38.4 degrees, pulse 102, blood pressure 118 over 76, and oxygen saturation is 95 percent on room air.
Doctor: I can hear some crackles at the right lower chest.
Doctor: My impression is a likely chest infection, possibly a right lower lobe pneumonia.
Doctor: I'd like a chest X-ray and a full blood count today.
Doctor: I'll start you on amoxicillin for seven days, and continue paracetamol for the fever.
Doctor: Come back in three days, or sooner if the breathing gets worse.
Patient: Thank you, daktari.""",
    },
    {
        "id": "sw-diabetes",
        "title": "Kiswahili/English - diabetes review (Baraka Otieno)",
        "language": "mixed",
        "suggested_patient": "Baraka Otieno",
        "text": """Daktari: Habari yako, mzee Baraka. Unaendeleaje na dawa za sukari?
Mgonjwa: Nzuri daktari, lakini nimekuwa nikienda haja ndogo mara nyingi usiku, kama mara nne.
Daktari: Hii imeanza lini?
Mgonjwa: Kama wiki mbili zilizopita.
Daktari: Unakunywa maji mengi pia? Unasikia kiu sana?
Mgonjwa: Ndiyo, kiu sana. Na miguu inawaka moto wakati mwingine, hasa usiku.
Daktari: Unameza Metformin kila siku kama tulivyokubaliana?
Mgonjwa: Wakati mwingine nasahau dose ya jioni.
Daktari: Na dawa ya pressure, Amlodipine?
Mgonjwa: Hiyo nameza kila asubuhi.
Daktari: Sawa. Blood pressure yako leo ni 148 over 92. Random blood sugar ni 14.2.
Daktari: Nimeangalia miguu, hakuna vidonda, lakini sensation imepungua kidogo kwa vidole.
Daktari: I think your sugar control is poor, and there are early signs of nerve involvement in the feet.
Daktari: Tutafanya HbA1c na kidney function test leo.
Daktari: Usisahau dose ya jioni ya Metformin. Rudi baada ya wiki mbili tuangalie majibu.
Mgonjwa: Asante sana daktari.""",
    },
]


def _next_workday(d: date, offset: int) -> date:
    d = d + timedelta(days=offset)
    while d.weekday() == 6:  # closed Sundays
        d += timedelta(days=1)
    return d


def seed_workflow(db) -> None:
    """Fictional appointments, health-camp referrals and follow-ups (runs once)."""
    from .models import Appointment, ContactAttempt, FollowUp, Referral

    if db.scalar(select(Referral).limit(1)):
        return
    today = date.today()
    pid = {p.full_name: p.id for p in db.scalars(select(Patient)).all()}
    d1, d2 = _next_workday(today, 1), _next_workday(today, 2)
    at = lambda d, h, m=0: datetime.combine(d, datetime.min.time()).replace(hour=h, minute=m)  # noqa: E731
    ago = lambda **kw: datetime.now() - timedelta(**kw)  # noqa: E731

    db.add_all([
        Appointment(patient_id=pid.get("Baraka Otieno"), requester_name="Baraka Otieno", requester_phone="0722 000 201",
                    department="Diabetes Clinic", appointment_type="Review", channel="phone", language="sw",
                    request_notes="Anaomba miadi ya kliniki ya kisukari wiki hii, asubuhi.",
                    preferred_date=d1, status="requested", created_at=ago(hours=20)),
        Appointment(requester_name="Mercy Wambui", requester_phone="0790 111 222", department="Eye Clinic",
                    appointment_type="New visit", channel="online", language="en",
                    request_notes="Blurred vision for 2 months, prefers afternoon.", preferred_date=d2,
                    status="requested", created_at=ago(hours=30)),
        Appointment(requester_name="Juma Mwinyi", requester_phone="0711 333 444", department="General OPD",
                    appointment_type="New visit", channel="phone", language="sw",
                    request_notes="Homa na kikohozi siku tatu.", preferred_date=d1, status="requested",
                    created_at=ago(hours=3)),
        Appointment(patient_id=pid.get("Harjit Singh Bhamra"), requester_name="Harjit Singh Bhamra",
                    requester_phone="0733 000 301", department="Cardiology", appointment_type="Review",
                    channel="phone", language="en", slot_start=at(d1, 9, 0), status="confirmed",
                    handled_by="Reception", created_at=ago(days=3)),
        Appointment(patient_id=pid.get("Grace Achieng Odhiambo"), requester_name="Grace Achieng Odhiambo",
                    requester_phone="0766 000 601", department="General OPD", appointment_type="Review",
                    channel="walk_in", language="en", slot_start=at(d1, 10, 30), status="confirmed",
                    handled_by="Reception", created_at=ago(days=1)),
    ])

    kib = "Kibera Community Health Camp - Nov 2026"
    eye = "Ruaraka Free Eye Camp - Nov 2026"
    refs = [
        Referral(full_name="Esther Nyokabi", phone="0701 555 101", age=58, sex="F", location="Kibera, Olympic",
                 campaign=kib, screened_on=today - timedelta(days=14), reason="Random blood sugar 16.8 mmol/L",
                 destination="Diabetes Clinic", priority="soon", assigned_officer="Faith (Outreach)",
                 status="contact_attempted"),
        Referral(full_name="Samuel Ouma", phone="0702 555 102", age=64, sex="M", location="Kibera, Gatwekera",
                 campaign=kib, screened_on=today - timedelta(days=14), reason="BP 172/104 on two readings",
                 destination="Cardiology", priority="urgent", assigned_officer="Faith (Outreach)",
                 status="awaiting_contact"),
        Referral(full_name="Halima Abdi", phone="0703 555 103", age=34, sex="F", location="Kibera, Makina",
                 campaign=kib, screened_on=today - timedelta(days=14), reason="Breast lump noted at screening",
                 destination="General OPD", priority="urgent", assigned_officer="Kevin (Outreach)",
                 status="contacted"),
        Referral(full_name="Peter Kiprono", phone=None, age=45, sex="M", location="Kibera, Laini Saba",
                 campaign=kib, screened_on=today - timedelta(days=14), reason="Persistent cough > 3 weeks",
                 destination="General OPD", priority="soon", status="newly_referred"),
        Referral(full_name="Agnes Moraa", phone="0705 555 105", age=29, sex="F", location="Kibera, Kianda",
                 campaign=kib, screened_on=today - timedelta(days=14), reason="Dental abscess",
                 destination="Dental", priority="routine", assigned_officer="Kevin (Outreach)",
                 status="closed", close_reason="Treated at another facility (patient report)"),
        Referral(full_name="John Mutua", phone="0706 555 106", age=71, sex="M", location="Ruaraka",
                 campaign=eye, screened_on=today - timedelta(days=5), reason="Suspected cataract, right eye",
                 destination="Eye Clinic", priority="routine", assigned_officer="Faith (Outreach)",
                 status="awaiting_contact"),
        Referral(full_name="Rose Atieno", phone="0707 555 107", age=52, sex="F", location="Ruaraka",
                 campaign=eye, screened_on=today - timedelta(days=5), reason="Raised eye pressure, query glaucoma",
                 destination="Eye Clinic", priority="soon", assigned_officer="Faith (Outreach)",
                 status="awaiting_contact"),
    ]
    db.add_all(refs)
    db.flush()
    db.add_all([
        ContactAttempt(referral_id=refs[0].id, by="Faith (Outreach)", outcome="no_answer", at=ago(days=10)),
        ContactAttempt(referral_id=refs[0].id, by="Faith (Outreach)", outcome="no_answer", at=ago(days=6),
                       notes="Phone off. Will try again in the evening."),
        ContactAttempt(referral_id=refs[2].id, by="Kevin (Outreach)", outcome="reached", at=ago(days=2),
                       notes="Agreed to come, needs a Saturday slot."),
    ])
    db.add_all([
        FollowUp(patient_id=pid.get("Grace Achieng Odhiambo"), source_type="investigation", action="Chase viral load result with lab",
                 due_date=today - timedelta(days=2), assigned_to="Dr. Mwangi", created_by="Dr. Mwangi"),
        FollowUp(patient_id=pid.get("Kipchoge Langat"), source_type="manual", action="Call mother to confirm folic acid supply",
                 due_date=today + timedelta(days=3), assigned_to="Nurse Wanjiku", created_by="Dr. Demo Clinician"),
        FollowUp(patient_id=pid.get("Harjit Singh Bhamra"), source_type="manual", action="Repeat INR and adjust warfarin dose",
                 due_date=d1, assigned_to="Dr. Nyambura", created_by="Dr. Nyambura"),
    ])
    db.commit()


def seed(db) -> None:
    _seed_patients(db)
    seed_workflow(db)


def _seed_patients(db) -> None:
    if db.scalar(select(Patient).limit(1)):
        return
    for i, p in enumerate(PATIENTS, start=1):
        db.add(Patient(mrn=f"T2C-{i:04d}", registered_at=datetime.now() - timedelta(days=60 - i * 7), **p))
    db.flush()
    # A few historic investigations so the tracker isn't empty.
    harjit = db.scalar(select(Patient).where(Patient.full_name == "Harjit Singh Bhamra"))
    grace = db.scalar(select(Patient).where(Patient.full_name == "Grace Achieng Odhiambo"))
    db.add_all([
        Investigation(patient_id=harjit.id, test_name="INR", ordered_by="Dr. Nyambura",
                      status="sample_collected", requested_at=datetime.now() - timedelta(days=4),
                      updated_at=datetime.now() - timedelta(days=3)),
        Investigation(patient_id=grace.id, test_name="Viral load", ordered_by="Dr. Mwangi",
                      status="requested", requested_at=datetime.now() - timedelta(days=9),
                      updated_at=datetime.now() - timedelta(days=9)),
    ])
    db.commit()

"""End-to-end API flow with Claude stubbed out (no API key needed).

Run from backend/:  .venv\\Scripts\\python.exe -m pytest -q
"""

import os
import tempfile

os.environ.setdefault("T2C_TEST", "1")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app import ai, db as dbmod  # noqa: E402


@pytest.fixture()
def client(monkeypatch):
    # Fresh database per test.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    tmp = tempfile.mkdtemp()
    eng = create_engine(f"sqlite:///{tmp}/t.db", connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=eng, autoflush=False, expire_on_commit=False)
    from app import main

    dbmod.Base.metadata.create_all(eng)
    with Session() as s:
        main.seed(s)

    def override():
        s = Session()
        try:
            yield s
        finally:
            s.close()

    main.app.dependency_overrides[dbmod.get_db] = override
    from app import ratelimit

    for lim in (ratelimit.draft_limiter, ratelimit.audio_limiter, ratelimit.write_limiter):
        lim.reset()
    yield TestClient(main.app)
    main.app.dependency_overrides.clear()


def fake_draft(transcript, language):
    F = ai.Finding
    return ai.ClinicalNoteDraft(
        detected_language="en",
        chief_complaint=[F(text="Cough and fever for 5 days", source_quote="bad cough and fever for about five days",
                           speaker="patient")],
        history_of_presenting_illness=[
            F(text="Productive cough, yellow sputum", source_quote="Yes, yellow phlegm", speaker="patient"),
            F(text="Night sweats", source_quote="I have been sweating a lot at night", speaker="patient"),  # invented
        ],
        past_medical_history=[], medications=[], allergies=[], family_social_history=[],
        vital_signs=[ai.Vital(name="Temperature", value="38.4", unit="C",
                              source_quote="Your temperature is 38.4 degrees")],
        examination_findings=[], clinician_assessment=[],
        plan=[F(text="Amoxicillin for 7 days", source_quote="I'll start you on amoxicillin for seven days",
                speaker="clinician")],
        investigations_ordered=[ai.OrderedTest(test_name="Chest X-ray",
                                               source_quote="I'd like a chest X-ray and a full blood count today")],
        missing_information=[], contradictions=[], safety_prompts=[],
    )


def test_full_flow(client, monkeypatch):
    from app.seed import SAMPLES

    monkeypatch.setattr(ai, "generate_draft", fake_draft)
    patients = client.get("/api/patients", params={"q": "Wanjiru"}).json()
    pid = patients[0]["id"]

    # Consent is mandatory.
    r = client.post("/api/consultations", json={"patient_id": pid, "clinician": "Dr. Test", "consent_confirmed": False})
    assert r.status_code == 400

    c = client.post("/api/consultations",
                    json={"patient_id": pid, "clinician": "Dr. Test", "consent_confirmed": True}).json()
    cid = c["id"]
    client.put(f"/api/consultations/{cid}/transcript",
               json={"text": SAMPLES[0]["text"], "source": "sample", "actor": "Dr. Test"})

    c = client.post(f"/api/consultations/{cid}/draft", json={"actor": "Dr. Test"}).json()
    assert c["status"] == "drafted"
    note = c["note_versions"][-1]["content"]
    hpi = note["sections"]["history_of_presenting_illness"]
    assert hpi[0]["verification"] == "verified"
    assert hpi[1]["verification"] == "not_found"  # invented item is caught

    types = {a["type"] for a in note["rule_alerts"]}
    assert "allergy" in types  # penicillin allergy vs amoxicillin
    flags = [a for a in note["rule_alerts"] if a["type"] == "red_flag"]
    assert [f["message"].split(" was")[0] for f in flags] == ["Chest pain"]  # not "difficulty breathing" (negated)
    assert flags[0]["source_quote"].startswith("Patient:")  # from the patient's statement, not the question
    assert "unverified" in types

    # Approval blocked while the unsupported item remains.
    r = client.post(f"/api/consultations/{cid}/approve", json={"actor": "Dr. Test"})
    assert r.status_code == 409

    # Clinician deletes it and saves -> new version.
    note["sections"]["history_of_presenting_illness"] = hpi[:1]
    c = client.put(f"/api/consultations/{cid}/note", json={"content": note, "actor": "Dr. Test"}).json()
    assert [v["kind"] for v in c["note_versions"]] == ["ai_draft", "clinician_edit"]

    c = client.post(f"/api/consultations/{cid}/approve", json={"actor": "Dr. Test"}).json()
    assert c["status"] == "approved"
    assert c["note_versions"][-1]["kind"] == "approved"

    p = client.get(f"/api/patients/{pid}").json()
    assert any(i["test_name"] == "Chest X-ray" for i in p["investigations"])

    log = client.get(f"/api/consultations/{cid}/audit").json()
    assert [e["action"] for e in log][-1] == "approve_note"


def test_original_transcript_preserved(client):
    pid = client.get("/api/patients").json()[0]["id"]
    cid = client.post("/api/consultations",
                      json={"patient_id": pid, "clinician": "Dr. T", "consent_confirmed": True}).json()["id"]
    client.put(f"/api/consultations/{cid}/transcript", json={"text": "Patient: cuogh", "actor": "Dr. T"})
    c = client.put(f"/api/consultations/{cid}/transcript", json={"text": "Patient: cough", "actor": "Dr. T"}).json()
    assert c["transcript_original"] == "Patient: cuogh"
    assert c["transcript_edited"] == "Patient: cough"

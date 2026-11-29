from datetime import date, timedelta

from test_flow import client  # noqa: F401  (fixture)


def next_monday():
    d = date.today() + timedelta(days=1)
    while d.weekday() != 0:
        d += timedelta(days=1)
    return d


def test_booking_no_double_booking(client):  # noqa: F811
    day = next_monday()
    a = client.post("/api/appointments", json={"requester_name": "Test Caller", "department": "Dental",
                                               "channel": "phone", "language": "sw", "actor": "Rec"}).json()
    b = client.post("/api/appointments", json={"requester_name": "Second Caller", "department": "Dental",
                                               "actor": "Rec"}).json()
    slot = f"{day}T09:00"
    r = client.post(f"/api/appointments/{a['id']}/confirm", json={"slot_start": slot, "actor": "Rec"})
    assert r.status_code == 200 and r.json()["status"] == "confirmed"
    assert "imethibitishwa" in r.json()["confirmation_message"]  # Kiswahili confirmation
    r = client.post(f"/api/appointments/{b['id']}/confirm", json={"slot_start": slot, "actor": "Rec"})
    assert r.status_code == 409
    r = client.post(f"/api/appointments/{b['id']}/confirm", json={"slot_start": f"{day}T09:10", "actor": "Rec"})
    assert r.status_code == 422  # not on the 30-min Dental grid
    slots = client.get("/api/slots", params={"department": "Dental", "day": str(day)}).json()
    assert next(s for s in slots if s["start"].endswith("09:00"))["appointment"]["id"] == a["id"]
    # Cancel requires a reason.
    assert client.post(f"/api/appointments/{a['id']}/status", json={"status": "cancelled", "actor": "Rec"}).status_code == 422


def test_referral_lifecycle(client):  # noqa: F811
    r = client.post("/api/referrals", json={
        "full_name": "Camp Person", "phone": "0700", "age": 50, "campaign": "Test Camp",
        "screened_on": str(date.today() - timedelta(days=20)), "reason": "High BP",
        "destination": "Cardiology", "priority": "urgent", "actor": "Out"}).json()
    rid = r["id"]
    assert r["status"] == "newly_referred" and r["overdue"]

    r = client.post(f"/api/referrals/{rid}/attempts", json={"outcome": "reached", "actor": "Out"}).json()
    assert r["status"] == "contacted"  # reached does NOT close
    assert any(x["id"] == rid for x in client.get("/api/referrals", params={"view": "outstanding"}).json())

    assert client.patch(f"/api/referrals/{rid}", json={"status": "closed", "actor": "Out"}).status_code == 422

    r = client.post(f"/api/referrals/{rid}/book", json={"slot_start": f"{next_monday()}T14:00", "actor": "Out"}).json()
    assert r["status"] == "appointment_booked"
    appt = r["appointments"][0]
    client.post(f"/api/appointments/{appt['id']}/status", json={"status": "attended", "actor": "Rec"})
    assert client.get(f"/api/referrals/{rid}").json()["status"] == "attended"

    r = client.post(f"/api/referrals/{rid}/register", json={"actor": "Out"}).json()
    assert r["patient_id"]


def test_followups_and_worklist(client):  # noqa: F811
    pid = client.get("/api/patients").json()[0]["id"]
    f = client.post("/api/followups", json={"patient_id": pid, "action": "Phone with results",
                                            "due_date": str(date.today() - timedelta(days=1)),
                                            "assigned_to": "Nurse A", "actor": "Dr"}).json()
    assert f["overdue"]
    wl = client.get("/api/worklist").json()
    assert wl[0]["overdue"]
    kinds = {w["kind"] for w in wl}
    assert {"followup", "booking", "referral"} <= kinds
    f = client.patch(f"/api/followups/{f['id']}", json={"status": "done", "actor": "Nurse A"}).json()
    assert f["status"] == "done" and f["completed_by"] == "Nurse A"
    d = client.get("/api/dashboard").json()
    assert "charts" in d and d["pending_bookings"] >= 3

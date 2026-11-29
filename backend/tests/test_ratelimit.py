from app import ai, ratelimit
from app.ratelimit import RateLimiter
from test_flow import client, fake_draft  # noqa: F401  (fixture)


def test_limiter_window():
    lim = RateLimiter(limit=2, window_seconds=60)
    assert lim.check("a") is None
    assert lim.check("a") is None
    retry = lim.check("a")
    assert retry is not None and 1 <= retry <= 61
    assert lim.check("b") is None  # separate client, separate budget


def test_draft_endpoint_limited(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ai, "generate_draft", fake_draft)
    # limit_draft() looks up the module-level limiter at call time, so swapping it works.
    monkeypatch.setattr(ratelimit, "draft_limiter", RateLimiter(limit=2))

    pid = client.get("/api/patients").json()[0]["id"]
    cid = client.post("/api/consultations",
                      json={"patient_id": pid, "clinician": "Dr", "consent_confirmed": True}).json()["id"]
    client.put(f"/api/consultations/{cid}/transcript", json={"text": "Patient: cough for two days.", "actor": "Dr"})

    codes = [client.post(f"/api/consultations/{cid}/draft", json={"actor": "Dr"}).status_code for _ in range(3)]
    assert codes[:2] == [200, 200]
    assert codes[2] == 429


def test_write_limit_returns_429_with_retry_after(client, monkeypatch):  # noqa: F811
    monkeypatch.setattr(ratelimit.write_limiter, "limit", 1)
    ratelimit.write_limiter.reset()
    body = {"full_name": "Test Person", "actor": "Rec"}
    assert client.post("/api/patients", json=body).status_code == 201
    r = client.post("/api/patients", json=body)
    assert r.status_code == 429
    assert "Retry-After" in r.headers
    assert client.get("/api/patients").status_code == 200  # reads are not limited

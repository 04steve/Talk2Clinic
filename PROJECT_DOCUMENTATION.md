# Talk2Clinic - Project Documentation

Claude Impact Lab Health hackathon · Guru Nanak Ramgarhia Sikh Hospital

This document explains the problem, the design decisions, how Claude is used, how the system is built, and what
is and isn't finished. For setup, see [README.md](README.md). For the live demo, see [DEMO_SCRIPT.md](DEMO_SCRIPT.md).

---

## 1. The hospital problem

The hackathon set three tracks of fixed problems for the hospital. Talk2Clinic is built around the
**Clinical and staffing** problem and also covers most of the **Front desk and outreach** problems.

### 1.1 Visit notes take too long (Clinical track, core focus)

> *"Doctors spend too long writing notes, and a draft only helps if it is quick to check and fix."*

Track rules: fictional data only · **a clinician checks and approves anything that matters** · **no invented
values** · public GitHub repo, donated to the hospital.

The judges' question: **"Would a clinician trust it and save time checking it?"**

The hard part isn't producing a draft. Any AI can write fluent notes. The hard part is making a draft that a
busy clinician can **verify in seconds** and **trust not to contain invented symptoms, values or diagnoses**.

### 1.2 Patients lost between steps (Front desk and outreach track, supporting modules)

- **Booking requests that slip.** Requests arrive by phone or online, in English or Kiswahili. Staff need to
  see free slots and confirm.
- **Lost after the health camp.** People referred at free health camps go uncalled. Who is booked, and who is
  still waiting?
- **"Where's my result?"** Reception needs a test's latest step, and a flag when it's old or missing.

Rule: **staff decide, not the tool.**

### 1.3 Who it helps

Doctors and clinical officers, nurses, reception and booking staff, the laboratory, and the outreach team.

---

## 2. How Talk2Clinic solves it

### 2.1 Design principle: AI assists, clinicians decide

| Track rule | How Talk2Clinic enforces it |
|---|---|
| No invented values | Every AI item must carry a verbatim transcript quote. The server checks every quote and marks items it can't find as **✗ not found**. |
| A clinician approves anything that matters | Drafts are labelled **"AI GENERATED - AWAITING CLINICIAN REVIEW"**. Only an approved version becomes the record. Approval is **blocked** while any ✗ item remains. |
| Quick to check and fix | Each line shows ✓/≈/✗ and who said it (patient or clinician). Clicking a quote highlights it in the transcript beside the note. Lines can be edited, deleted or added in place. |
| Fictional data only | All seed patients, staff, camps and transcripts are invented. |
| Staff decide | Priorities, slots, closing referrals and approvals are always staff actions. Being *reached* never closes a referral, and closing requires a reason. |

### 2.2 The consultation workflow

```
 Select patient ──► Consent confirmed? ──no──► cannot start
                         │yes
                         ▼
   ┌──────── Capture ─────────┐
   │ record (browser mic)     │
   │ upload audio file        │──► Whisper (local) ──┐
   │ type / paste transcript  │──────────────────────┤
   └──────────────────────────┘                      ▼
                                       Transcript review & correction
                                       (original kept, edits stored separately)
                                                      │
                                                      ▼
                                       Claude drafts structured SOAP note
                                                      │
                                                      ▼
                                       Server verifies every quote ✓ ≈ ✗
                                       + rule-based review prompts
                                                      │
                          ┌───────────────────────────┼─────────────────┐
                          ▼                           ▼                 ▼
                    Edit / delete / add          Regenerate       Reject (reason logged)
                          │
                          ▼
                 Approve (blocked while ✗ items remain)
                          │
                          ▼
     Approved version saved · tests ordered → Investigations · optional follow-up action
```

Consultation status: `created → transcribed → drafted → approved` (a rejected draft goes back to `transcribed`).

### 2.3 Rule-based review prompts (no AI)

[`backend/app/safety.py`](backend/app/safety.py) runs predictable, explainable checks. Each prompt states its source.

| Check | Example | Source shown to the clinician |
|---|---|---|
| Recorded allergy vs medicine mentioned | Record: *Penicillin*. Transcript: *"I'll start you on amoxicillin"* | Patient record + transcript sentence |
| Red-flag symptom (English + Kiswahili) | *chest pain*, *maumivu ya kifua*, *kukohoa damu*, *degedege* … | Transcript sentence |
| Missing vital signs | No vitals in the note | Note completeness rule |
| Unverified AI items | Count of ✗ items | Quote verification |

Red-flag matching ignores **questions** ("Any chest pain?") and **negations** ("no difficulty breathing",
"hakuna …"), so clinicians aren't flooded with false alarms.

### 2.4 Front desk and outreach

- **Appointments.** Department schedules: OPD, Diabetes, Eye, Maternal & Child Health, Cardiology, Dental.
  Each has its own slot length. Clinics run Mon-Fri 08:00-13:00 and 14:00-17:00, Sat 08:00-13:00, closed Sundays.
  - Booking requests record the channel, the caller's language and their words.
  - The server refuses double bookings and times that aren't valid slots.
  - Confirming generates a message in English or Kiswahili for staff to read out or copy.
- **Health-camp referrals.** Priority is set by staff: urgent = 2 days, soon = 7, routine = 14 from the screening date.
  - Every contact attempt is logged.
  - The referral status follows bookings and attendance.
  - There's a summary per camp: referred / still waiting / booked / attended / overdue.
- **Investigations.** Requested → awaiting sample → sample collected → processing → completed → result available → reviewed.
  - Tests are flagged as overdue after 3 days.
  - A result must be entered before a test can be marked "result available".
- **Follow-up queue.** One list combining follow-up actions, unconfirmed bookings, outstanding referrals,
  delayed tests and results awaiting review. Overdue items come first.

### 2.5 Trust boundaries: enforced in code vs. requested in the prompt

A prompt is a request to the model, not a guarantee. This table separates what the **server enforces**
(holds even if Claude misbehaves) from what we only **ask Claude to do**, and from what **isn't protected yet**.

**Enforced in code (server-side)**

| Guarantee | Where |
|---|---|
| A consultation can't start without confirmed consent | `main.py` `create_consultation` |
| Every AI item's quote is checked against the transcript; ✗ items block approval until edited, confirmed or deleted | `ai.py` `verify_quote`, `main.py` `approve` |
| Only a draft awaiting review can be edited or approved; approved notes are closed | `main.py` status checks |
| The original transcript is never overwritten; corrections are stored separately | `main.py` `save_transcript` |
| Note versions are append-only (new row per draft, edit and approval) | `models.py` `NoteVersion` |
| Claude never receives the stored patient record, only the transcript | `ai.py` `generate_draft` |
| Allergy, red-flag and missing-vitals prompts are deterministic rules, not AI | `safety.py` |
| No double booking; only valid slots; cancelling or rejecting needs a reason | `workflow.py` `check_slot`, `set_appointment_status` |
| Reaching someone never closes a referral; closing needs a reason | `workflow.py` `add_attempt`, `update_referral` |
| A test result must be entered before "result available" | `main.py` `update_investigation` |
| Rate limits on AI drafts (10/min), audio uploads (6/min) and all writes (120/min) per client | `ratelimit.py` |
| The API key is read only by the backend and never sent to the browser | `ai.py`, `.env` |

**Requested in the prompt only (not guaranteed)**

| Behaviour | Why it matters / mitigation |
|---|---|
| The `text` of an item faithfully reflects its quote | ⚠️ **Verification proves the quote exists, not that the summary matches it.** "Denies chest pain" could be written as "Chest pain". Mitigation: the quote is shown under every line, and the clinician reviews before approval. |
| Speaker attribution (patient vs clinician) is correct | Shown as a badge; the clinician can see the quoted line's speaker in the transcript. |
| No inferred diagnosis in Assessment | Assessment items still need a verifiable quote of the clinician's words. |
| Missing information and contradictions lists are complete | Helpful hints only, never treated as exhaustive. |
| `safety_prompts` from Claude | Shown alongside the rule-based prompts; the rule-based ones don't depend on Claude. |

**Not protected yet (known gaps)**

| Gap | Consequence | Fix before real use |
|---|---|---|
| No authentication or roles | Anyone with network access can approve notes under any name; "Signed in as" is self-declared | Login + role-based access (doctor, nurse, reception, lab, outreach, admin) |
| Rate limits are in memory and per client address | They reset on restart, and everyone behind one proxy shares a budget. They cap cost and load; they don't stop abuse | Per-user limits after login; a gateway-level limiter in production |
| CORS allowlist | Only stops other websites' browser scripts; it isn't access control | Authentication |
| No encryption at rest | The SQLite file and audio recordings are readable by anyone with disk access | Encrypted storage, backups and retention policy |

---

## 3. How Claude is used

### 3.1 Where Claude runs

Claude is called in **one place**: [`backend/app/ai.py`](backend/app/ai.py) → `generate_draft()`, when the
clinician clicks **Generate draft note** (or **Regenerate**). No other part of the system uses AI.

| Setting | Value | Why |
|---|---|---|
| Model | `claude-opus-5-5` (override with `T2C_MODEL`) | Strongest current model for careful extraction |
| Output | Structured outputs via `client.beta.messages.parse(output_format=ClinicalNoteDraft)` | Guarantees valid, typed JSON, so no fragile parsing |
| Effort | `medium` (override with `T2C_EFFORT`) | Balances speed and care for a clinic setting |
| Refusal fallback | Server-side `fallbacks="default"` (beta `server-side-fallback-2026-07-01`) | If the model declines, the request is retried on a fallback model in the same call |
| Input | Transcript + language selected by the clinician **only** | Claude never sees the stored patient record |

### 3.2 Output schema

Each section is a list of findings: `{text, source_quote, speaker}`.

`chief_complaint` · `history_of_presenting_illness` · `past_medical_history` · `medications` · `allergies` ·
`family_social_history` · `vital_signs` (name, value, unit, quote) · `examination_findings` ·
`clinician_assessment` · `plan` · `investigations_ordered` · `missing_information` · `contradictions` ·
`safety_prompts` · `detected_language`

### 3.3 Prompt rules (summary)

1. Record only what is said. Never add symptoms, findings, values, diagnoses, doses or plans.
2. Every item needs a quote copied **character for character** in the original language. Write `text` in English.
3. Keep patient-reported symptoms separate from clinician-stated findings.
4. Include examination findings and vital signs only if the clinician says them.
5. The assessment contains only what the clinician says out loud. Never infer a diagnosis.
6. A denied symptom is a negative; a symptom never asked about is **left out**, not recorded as a negative.
7. List missing information and contradictions. Safety prompts are prompts for review, never advice.

### 3.4 Verification: trust, but check

The prompt asks Claude not to invent anything, and the code checks that it didn't.

```
for each item:
    q = normalise(item.source_quote)        # lower-case, strip punctuation, collapse spaces
    t = normalise(transcript)
    if q in t:                         → "verified"     ✓
    elif longest common run ≥ 85% of q → "approximate"  ≈
    else:                              → "not_found"    ✗  (blocks approval)
```

A clinician can clear a ✗ item by editing it, deleting it, or clicking **"I confirm this was said"**. All three
actions are saved in the version history.

### 3.5 Failure handling

| Situation | What the clinician sees |
|---|---|
| No API key configured | "Claude is not configured" and the draft button is disabled. Typing the note by hand is still possible. |
| Authentication, rate-limit, connection or API error | A specific message. Nothing is saved. |
| `stop_reason == "refusal"` (after fallback) | "Claude declined to draft this note. Write the note manually." |
| Truncated output | "The draft was incomplete. Try regenerating." |

### 3.6 Data protection note

The transcript is sent to the Claude API to draft the note. Speech-to-text runs locally, so **audio never leaves
the hospital network**. Before real use, the hospital must decide whether sending transcripts to the API is
acceptable under its data-protection obligations. The alternative is to keep AI drafting off and use only the
local features.

---

## 4. Architecture

```
┌──────────── Browser (React + Vite, :5173) ────────────┐
│ Dashboard · Patients · Consultation workspace ·       │
│ Investigations · Appointments · Referrals · Follow-ups│
└───────────────┬───────────────────────────────────────┘
                │ /api (Vite dev proxy)
┌───────────────▼──────────── FastAPI (:8000) ──────────┐
│ main.py      patients, consultations, notes, approval │
│ workflow.py  appointments, referrals, follow-ups      │
│ safety.py    rule-based prompts                       │
│ ai.py ───────────────► Claude API (HTTPS)             │
│ stt.py ──► faster-whisper (local CPU, offline)        │
│ SQLAlchemy ──► SQLite (backend/data/talk2clinic.db)   │
└───────────────────────────────────────────────────────┘
```

### 4.1 Data model

| Table | Purpose |
|---|---|
| `patients` | Demographics, allergies, conditions, medications (JSON lists) |
| `consultations` | Status, consent, language, audio path, **original** transcript + segments, **edited** transcript, approval |
| `note_versions` | Immutable versions: `ai_draft`, `clinician_edit`, `approved`, each with author and time |
| `investigations` | Tests ordered and their status / result |
| `appointments` | Requests and booked slots, channel, language, link to a referral |
| `referrals`, `contact_attempts` | Health-camp referrals and the call log |
| `followups` | Follow-up actions with an owner and due date |
| `audit_log` | Who did what, when, to which record |

### 4.2 Main API endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/health` | Claude configured? Speech-to-text engine? |
| GET/POST | `/api/patients`, `/api/patients/{id}` | Search, register, profile |
| POST | `/api/consultations` | Start (requires `consent_confirmed: true`) |
| POST | `/api/consultations/{id}/audio` | Upload audio → local transcription |
| PUT | `/api/consultations/{id}/transcript` | Enter or correct the transcript |
| POST | `/api/consultations/{id}/draft` | Claude draft + verification + review prompts |
| PUT | `/api/consultations/{id}/note` | Save clinician edits (new version) |
| POST | `/api/consultations/{id}/approve` · `/reject` | Approve (blocked by ✗ items) / reject |
| GET | `/api/consultations/{id}/audit` | Audit trail |
| GET/PATCH | `/api/investigations` | Track and update tests |
| GET | `/api/slots?department=&day=` | Department schedule with booked slots |
| POST | `/api/appointments` · `/{id}/confirm` · `/reschedule` · `/status` | Booking workflow |
| GET/POST/PATCH | `/api/referrals`, `/{id}/attempts`, `/{id}/book`, `/{id}/register` | Referral workflow |
| GET/POST/PATCH | `/api/followups`, `GET /api/worklist` | Follow-ups and the combined work queue |
| GET | `/api/dashboard` | Counts and chart data |

Interactive API docs are available at http://localhost:8000/docs while the backend is running.

---

## 5. Testing

| Test | What it proves |
|---|---|
| `tests/test_flow.py::test_full_flow` | Consent required; an invented item is caught (✗); allergy prompt fires; red flag fires on the patient's statement but not on a question or negation; approval blocked until fixed; versions and audit recorded; ordered tests appear in investigations |
| `tests/test_flow.py::test_original_transcript_preserved` | Corrections never overwrite the original transcript |
| `tests/test_workflow.py::test_booking_no_double_booking` | Double booking refused; times off the slot grid refused; Kiswahili confirmation message; cancelling needs a reason |
| `tests/test_workflow.py::test_referral_lifecycle` | Reaching someone doesn't close the referral; closing needs a reason; booking and attendance update the referral; registering as a patient works |
| `tests/test_workflow.py::test_followups_and_worklist` | Overdue follow-ups come first; work queue combines all sources; completing a follow-up records who did it |
| `tests/test_ratelimit.py` | Sliding-window limiter counts each client separately; the third AI draft within the limit window gets 429; write cap returns 429 with `Retry-After` while reads stay allowed |

All automated tests stub Claude, so they run without an API key: `cd backend; .\.venv314\Scripts\python -m pytest -q`.

Manual checks:
- `tests/live_claude_check.py` sends the two fictional demo transcripts to the **real** Claude API and prints
  each item with its verification result. Needs a key; costs a few cents.
- `tests/ui_preview_server.py` runs a throwaway backend with a stubbed draft and a temporary database,
  for screenshots.

---

## 6. Status and known limitations

| Area | Status |
|---|---|
| Claude drafting | Built; tested only with a stubbed response. **Not yet run against the live API.** Run `tests/live_claude_check.py` once a key is added. |
| Speech-to-text | Works offline (an English test recording transcribed correctly). **Kiswahili and mixed-language accuracy untested.** The first transcription after start-up can take ~1 minute while the model loads. |
| Live browser recording | Built (MediaRecorder, pause/resume, timer, permission errors). **Not yet tested by hand.** |
| Transcription speed | Runs after recording stops, not in real time, on the CPU. Long recordings take minutes. |
| Authentication / roles | **Not built.** Anyone with access to the app can do everything. Required before real use. |
| SMS / WhatsApp | Not built. Messages are generated for staff to copy. |
| Database | SQLite, schema created automatically. No migrations (Alembic) yet. |
| Deployment | Development servers only. No production build, HTTPS or backups configured. |

## 7. Roadmap

1. Run the live Claude check on varied fictional transcripts and tune the prompt.
2. Test Kiswahili and code-switched audio; consider a larger Whisper model if accuracy is low.
3. Add login and role-based access: doctor, nurse, reception, laboratory, outreach, admin.
4. PostgreSQL + Alembic migrations, encrypted backups, HTTPS on the hospital network.
5. SMS confirmations and reminders (e.g. Africa's Talking) for bookings and camp referrals.
6. Evaluation with clinicians: time to approve a note vs writing by hand, and how many edits each draft needs.

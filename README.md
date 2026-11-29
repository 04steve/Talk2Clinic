# Talk2Clinic

**AI-assisted clinical documentation and patient follow-up for Guru Nanak Ramgarhia Sikh Hospital.**
Built for the Claude Impact Lab Health hackathon.

> **AI assists. Clinicians decide.** Every AI-drafted line links to the exact words in the consultation
> that support it, and nothing enters the patient record until a clinician approves it.
>
> All patient data in this repository is fictional.

![Note review: every AI line is checked against the transcript](docs/screenshots/review.png)
<sub>Note-review screen, rendered with the test suite's stubbed AI response (see [Project status](#project-status)).</sub>

---

## The problem

Doctors at the hospital spend much of a consultation writing notes instead of looking at the patient. A draft
written by AI only saves time if the doctor can **check it quickly** and **trust that nothing was made up**.
Around the consultation, patients slip through the cracks. Phone bookings in English and Kiswahili go
unconfirmed. People referred at free health camps are never called. Reception can't tell whether a test
result is late or missing.

## What Talk2Clinic does

| | |
|---|---|
| 🎙 **Capture** | Record the consultation in the browser, upload an audio file, or type/paste a transcript. Consent is required before recording starts. |
| 📝 **Transcribe** | Offline speech-to-text (Whisper, running locally) for English and Kiswahili. The original transcript is kept; corrections are stored separately. |
| 🤖 **Draft** | Claude turns the transcript into a structured SOAP note. Every item carries a verbatim quote from the transcript. |
| ✅ **Verify** | The server checks every quote against the transcript: ✓ found, ≈ close match, ✗ not found. Approval is **blocked** until the clinician fixes, confirms or deletes every ✗ item. |
| ⚠️ **Review prompts** | Rule-based checks (no AI): the recorded allergy vs a medicine mentioned (e.g. penicillin ↔ amoxicillin), red-flag symptoms in English and Kiswahili (questions and negations are ignored), missing vital signs. |
| 🧾 **Approve** | Approval saves a new version, records who approved it and when, and adds the tests the doctor ordered to the investigations tracker. Full version history and audit trail. |
| 📅 **Front desk** | Booking requests by phone, online or walk-in, in English or Kiswahili. Staff pick free slots and double-booking is blocked. A confirmation message is generated in the caller's language. |
| 🏕 **Outreach** | Health-camp referral tracking: contact attempts, staff-set priority with due dates, booking straight into a slot, overdue flags. Reaching someone never closes their referral. |
| 📋 **Follow-up queue** | One list of everything waiting on someone: follow-ups, unconfirmed bookings, unbooked referrals, delayed lab tests, results to review. |

More detail: **[PROJECT_DOCUMENTATION.md](PROJECT_DOCUMENTATION.md)** · 3-minute demo: **[DEMO_SCRIPT.md](DEMO_SCRIPT.md)**

| Dashboard | Appointments |
|---|---|
| ![Dashboard](docs/screenshots/dashboard.png) | ![Appointments](docs/screenshots/appointments.png) |
| **Health-camp referrals** | **Follow-up queue** |
| ![Referrals](docs/screenshots/referrals.png) | ![Follow-up queue](docs/screenshots/followups.png) |

## How Claude is used

Claude (`claude-opus-5-5`) does **one job**: it turns a consultation transcript into a structured draft note.

- **Structured outputs.** The response must match a strict schema (complaints, history, vitals, examination,
  the clinician's own assessment, plan, tests ordered, missing information, contradictions). Every item has
  `text`, `source_quote` and `speaker` (patient / clinician).
- **Grounding rules in the prompt.** Record only what was said. Don't infer a diagnosis. A symptom that wasn't
  asked about is not a negative. Copy quotes word for word in the original language (Kiswahili quotes stay in
  Kiswahili).
- **Verified in code, not just trusted.** After Claude responds, [`backend/app/ai.py`](backend/app/ai.py)
  checks every quote against the transcript. Items Claude made up show up in red and block approval.
- **Minimum context.** Claude sees only the transcript, never the patient's stored record, so old history
  can't appear in today's note as if it had been discussed.
- **Refusals and errors are handled.** If Claude declines or errors, the clinician gets a clear message and can
  write the note by hand. Nothing is filled in automatically.
- **Cost and load are capped.** AI drafts are rate-limited (10/min per client by default), as are audio uploads
  and all writes.

What the server enforces versus what the prompt only requests, including the gaps, is set out in
[Trust boundaries](PROJECT_DOCUMENTATION.md#25-trust-boundaries-enforced-in-code-vs-requested-in-the-prompt).

## Project status

Honest status as of submission:

| Feature | Status |
|---|---|
| Patients, consultations, consent gate, transcript editing, version history, audit trail | ✅ Working, covered by automated tests |
| Quote verification, approval blocking, rule-based review prompts | ✅ Working, covered by automated tests |
| Appointments, double-booking prevention, health-camp referrals, follow-up queue, investigations, dashboard | ✅ Working, covered by automated tests and checked in the browser |
| Offline speech-to-text (faster-whisper) | ✅ Working: an English test recording transcribed correctly. ⚠️ **Kiswahili accuracy not yet tested** with real speech |
| Live microphone recording in the browser | ⚠️ Built (MediaRecorder, pause/resume, timer). **Not yet tested by hand** in a browser |
| **Claude note drafting** | ⚠️ Built and tested with a **stubbed** Claude response. **Not yet run against the live Claude API** (needs an `ANTHROPIC_API_KEY`) |
| User login and role-based access | ❌ Not built. "Signed in as" is a free-text name used for the audit trail |
| SMS sending | ❌ Not built. Confirmation messages are shown for staff to copy |
| PostgreSQL / migrations | ❌ Uses SQLite. Models use SQLAlchemy, so moving to PostgreSQL is possible but not done |

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite, React Router, plain CSS |
| Backend | Python, FastAPI, Pydantic, SQLAlchemy 2 |
| Database | SQLite (file in `backend/data/`, created and seeded automatically) |
| AI drafting | Claude API (`claude-opus-5-5`) via the official `anthropic` Python SDK, structured outputs |
| Speech-to-text | faster-whisper (`small` model), runs locally on the CPU; no audio leaves the machine |
| Tests | pytest + FastAPI TestClient (Claude stubbed, so no key is needed) |

## Installation (Windows)

**Requirements:** Python 3.11-3.14 (use 3.14 or lower if you want speech-to-text), Node.js 18+, and an
[Anthropic API key](https://console.anthropic.com/) for AI drafting (optional: everything else works without it).

```powershell
git clone https://github.com/<your-username>/talk2clinic.git
cd talk2clinic

# Backend
cd backend
py -3.14 -m venv .venv314
.\.venv314\Scripts\pip install -r requirements-local.txt
Copy-Item .env.example .env
notepad .env            # paste your key after ANTHROPIC_API_KEY=  and save
cd ..

# Frontend
cd frontend
npm install
cd ..

# Start both servers and open the browser
powershell -ExecutionPolicy Bypass -File .\start-talk2clinic.ps1
```

The app opens at **http://localhost:5173** (the API runs on port 8000). The first start downloads the Whisper
model (~480 MB) once; after that it works without internet, except for Claude drafting.

<details>
<summary>macOS / Linux</summary>

```bash
cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements-local.txt && cp .env.example .env
.venv/bin/python -m uvicorn app.main:app --port 8000      # terminal 1
cd frontend && npm install && npm run dev                 # terminal 2
```
</details>

**Run the tests:** `cd backend; .\.venv314\Scripts\python -m pytest -q`

**Reset the demo data:** stop the backend, delete `backend/data/talk2clinic.db`, start again.

## Deploying to Vercel (online demo)

`vercel.json` deploys the app as one Vercel project with two [services](https://vercel.com/docs/services):
`frontend` (Vite, public at `/`) and `backend` (FastAPI, public at `/api/*`). The browser calls `/api/...` on
the same domain, so no CORS or service bindings are needed.

1. Import the GitHub repo at [vercel.com/new](https://vercel.com/new). Vercel reads `vercel.json`.
2. In **Project → Settings → Environment Variables**, add `ANTHROPIC_API_KEY`.
3. Deploy.

**Alternative: two separate Vercel projects** (the current live demo):

| Project | Root Directory | Notes |
|---|---|---|
| Backend | `backend` | Entry: `backend/index.py`. Add `ANTHROPIC_API_KEY` here. |
| Frontend | `frontend` | `frontend/vercel.json` forwards `/api/*` to the backend's URL, so the browser stays on one domain (no CORS). If the backend URL changes, update it there. |

What's different online (by design, not bugs):

| | Local | Vercel |
|---|---|---|
| Speech-to-text | ✅ Offline Whisper | ❌ Not available (too large for serverless). Use "Type / paste transcript" |
| Database | SQLite file, persists | SQLite in `/tmp`: **resets** when the function restarts, and isn't shared between instances. Fine for a demo with fictional data, not for real use |
| Audio upload size | 50 MB | Vercel caps request bodies at 4.5 MB (and transcription is off anyway) |
| Access | Your machine only | **Public URL with no login.** Rate limits cap spending (10 AI drafts/min, 120 writes/min), but they're kept in memory per function instance, so they reset on restart and aren't a hard budget. Anyone with the link can still use the app: turn on Vercel Deployment Protection or keep the URL private, and set a spend limit in the Claude Console |

## Safety and privacy

- **Fictional data only.** All patients, staff names, camps and transcripts in [`backend/app/seed.py`](backend/app/seed.py) are invented.
- **No secrets in the repo.** `.env`, the database and audio recordings are git-ignored. The API key is read
  only by the backend and never sent to the browser.
- **Not a medical device.** Talk2Clinic does not diagnose, prescribe or recommend treatment. Every alert is
  labelled as a prompt for professional review.
- **Before any real use**, the hospital would need: user login and roles, encryption at rest, a data-protection
  review under Kenya's Data Protection Act, and a decision on whether transcripts may be sent to the Claude API.

## Repository layout

```
talk2clinic/
├── backend/
│   ├── app/
│   │   ├── main.py        API: patients, consultations, notes, investigations, dashboard
│   │   ├── workflow.py    API: appointments, referrals, follow-ups, work queue
│   │   ├── ai.py          Claude drafting + quote verification
│   │   ├── safety.py      Rule-based review prompts (allergies, red flags, missing vitals)
│   │   ├── stt.py         Offline speech-to-text (faster-whisper)
│   │   ├── models.py      Database tables
│   │   └── seed.py        Fictional demo data and transcripts
│   ├── tests/             Automated tests + manual live-check scripts
│   ├── requirements.txt         Core dependencies (installed by Vercel)
│   └── requirements-local.txt   Core + offline speech-to-text (local installs)
├── frontend/src/          React app (pages/, components/)
├── docs/screenshots/
├── start-talk2clinic.ps1  One-command launcher (Windows)
├── vercel.json            Vercel services config (frontend + backend)
├── PROJECT_DOCUMENTATION.md
└── DEMO_SCRIPT.md
```

## Licence

No licence has been chosen yet. The hackathon rules say the repository is donated to the hospital, so the team
and the hospital should agree a licence (e.g. MIT or Apache-2.0) before publishing. Until then, all rights are
reserved by default.

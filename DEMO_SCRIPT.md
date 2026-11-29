# Talk2Clinic - 3-Minute Demo Script

For the presenter. Times are cumulative. **Bold lines are what to say**; plain text is what to click.

---

## Before you present (10 minutes beforehand)

- [ ] `backend\.env` contains a working `ANTHROPIC_API_KEY`. Check it with:
      `cd backend; .\.venv314\Scripts\python tests\live_claude_check.py` (it should print two drafted notes).
- [ ] Reset to clean demo data: stop the backend, rename `backend\data\talk2clinic.db` (keep it as a backup), start again.
- [ ] Run `.\start-talk2clinic.ps1`, then wait ~1 minute so the speech model finishes loading.
- [ ] The sidebar shows **● Claude connected** and **● Speech-to-text ready**.
- [ ] **Make a backup consultation:** draft and approve one note for Baraka Otieno using the Kiswahili demo
      transcript. If the network is slow during the demo, open this one instead of waiting.
- [ ] Browser zoom at 110-125% so the room can read it. Close other tabs. Set "Signed in as" to a fictional
      name, e.g. *Dr. Amani Otieno*.

If Claude is **not** available on the day, use **Plan B** at the bottom. Don't present a stubbed draft as a
live AI result.

---

## 0:00-0:20 · The problem

Dashboard is on screen.

**"At Guru Nanak Ramgarhia, doctors spend too much of each consultation writing notes. AI can draft notes, but
a draft only helps if the doctor can check it in seconds and trust that nothing was made up. Talk2Clinic is
built around that one question: would a clinician trust it?"**

## 0:20-0:45 · Start a consultation

Click **New consultation** → select **Wanjiru Kamau**.

**"Wanjiru has a recorded penicillin allergy. We read the consent script in English or Kiswahili. The system
won't start without consent."** Tick consent → **Start consultation**.

**"The doctor can record live or upload audio. Speech-to-text runs offline on the hospital's own machine, so no
audio leaves the building. To save time I'll use a fictional recorded consultation."**

Click **Type / paste transcript** → **"English - cough and fever"** demo → **Save transcript** → **Generate draft note**.

*(While Claude works, about 15-40 seconds):* **"Claude drafts a structured SOAP note, but with one hard rule:
every line must quote the exact words from the consultation that support it."**

## 0:45-1:45 · The trust features (the heart of the demo)

1. Point to the amber banner: **"Everything is marked AI-generated and awaiting review. Nothing goes in the
   record until a clinician approves it."**
2. Point to the ✓ badges: **"Our server checks every quote against the transcript. Green means the words were
   really said. If Claude invents something, like a symptom nobody mentioned, it turns red and approval is
   blocked until the doctor deals with it."**
3. Click any quote → it highlights in the transcript on the right. **"Checking a line takes one click."**
4. Point to the review prompts:
   - **Allergy:** **"The record says penicillin allergy, and the doctor just said amoxicillin. That's a
     penicillin. This check is a plain rule, not AI, and it shows exactly where it came from."**
   - **Chest pain:** **"Red-flag symptoms are flagged in English and Kiswahili, but not when the doctor only
     asked about them or the patient said 'no'."**
   - **Contradiction:** if Claude listed one, **"Five days or three days? The patient said both."**
5. Point to the badges "Patient reported" / "Clinician stated" and "Not discussed".
   **"It keeps who-said-what separate, and something that wasn't discussed is never recorded as a negative."**
6. Edit one line, e.g. tidy the wording of the plan. Click **Approve & save to record** → confirm.
   **"Approved, with the doctor's name and time, a full version history, and the ordered chest X-ray and blood
   count have gone straight to the lab tracker."**

## 1:45-2:30 · Nobody falls through the cracks

1. **Appointments.** On **Juma Mwinyi** (a Kiswahili phone request) click **Choose slot & confirm** → click a slot.
   **"Booking requests in English or Kiswahili. Staff pick the slot, double-booking is impossible, and the
   confirmation comes out in the caller's own language."** Point to the Kiswahili message.
2. **Camp referrals.** **"People referred at free health camps used to go uncalled. Here every call is logged,
   priorities have due dates, and four Kibera referrals are already overdue."** Open **Samuel Ouma**
   (urgent, BP 172/104).
3. **Follow-up queue.** **"And one list of everything waiting on someone: bookings, referrals, late lab tests,
   results to review. Overdue items come first."**

## 2:30-3:00 · Close

Back to the **Dashboard**.

**"Talk2Clinic uses Claude for the one thing AI is good at, which is turning conversation into structure, and
it uses code and clinicians for everything that needs trust. Every AI line is checked against the transcript,
and nothing becomes part of the record until a clinician approves it. Audio stays local and the data is
fictional. The code is open-source, for the hospital. What's next: login and roles, and testing with real
Kiswahili consultations. Thank you."**

---

## Plan B - if Claude isn't available

Do 0:00-0:45 as normal up to **Save transcript**. Then:

**"Drafting needs the Claude API, which isn't available on this network right now, so let me show the safety
design instead."** Show the review-screen screenshot (`docs/screenshots/review.png`) and say clearly:
**"This screenshot uses a test response, not a live one. It includes a symptom we deliberately invented, 'night
sweats', and you can see it's caught in red and approval is blocked."**

Then continue with the 1:45 section (all front-desk features work without Claude).

## Likely judge questions

| Question | Answer |
|---|---|
| What if Claude makes something up? | Every item needs a verbatim quote. The server checks it and blocks approval for anything it can't find. Automated test: `test_full_flow`. |
| Does patient data go to the cloud? | Audio: no, transcription is local. The transcript is sent to the Claude API for drafting. Before real use the hospital decides whether that's acceptable. Everything else runs on the hospital network. |
| Kiswahili? | Speech-to-text is multilingual, and quotes are kept in Kiswahili while the note is written in English. Honest status: Kiswahili audio accuracy hasn't been tested with real speakers yet. |
| What isn't finished? | Login/roles, SMS sending, PostgreSQL, a production deployment. See README → Project status. |
| How do you know it saves time? | Not measured yet. The next step is timing note approval against writing by hand, with the hospital's clinicians. |

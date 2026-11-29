"""Clinical note drafting with Claude.

Design rules (enforced in prompt AND in code):
- Every extracted item must carry a verbatim `source_quote` from the transcript.
- After generation, every quote is checked against the transcript. Items whose
  quote cannot be found are marked `not_found` so the clinician sees them in red.
- The model only sees the transcript (not the patient's stored record), so it
  cannot copy old history into the note as if it were discussed today.
"""

import difflib
import os
import re
from datetime import datetime
from typing import Literal

import anthropic
from pydantic import BaseModel, Field

MODEL = os.getenv("T2C_MODEL", "claude-opus-5-5")
EFFORT = os.getenv("T2C_EFFORT", "medium")


# ---------- Structured output schema ----------

class Finding(BaseModel):
    text: str = Field(description="Concise clinical phrasing in English.")
    source_quote: str = Field(
        description="Exact words copied from the transcript, in the original language, that support this item."
    )
    speaker: Literal["patient", "clinician", "unclear"]


class Vital(BaseModel):
    name: str
    value: str
    unit: str
    source_quote: str


class OrderedTest(BaseModel):
    test_name: str
    source_quote: str


class Contradiction(BaseModel):
    description: str
    source_quotes: list[str]


class SafetyPrompt(BaseModel):
    prompt: str = Field(description="A short prompt for the clinician to review. Never a diagnosis or treatment.")
    source_quote: str


class ClinicalNoteDraft(BaseModel):
    detected_language: Literal["en", "sw", "mixed"]
    chief_complaint: list[Finding]
    history_of_presenting_illness: list[Finding]
    past_medical_history: list[Finding]
    medications: list[Finding]
    allergies: list[Finding]
    family_social_history: list[Finding]
    vital_signs: list[Vital]
    examination_findings: list[Finding]
    clinician_assessment: list[Finding]
    plan: list[Finding]
    investigations_ordered: list[OrderedTest]
    missing_information: list[str]
    contradictions: list[Contradiction]
    safety_prompts: list[SafetyPrompt]


SYSTEM_PROMPT = """You are a clinical documentation assistant at a hospital in Kenya. You turn a doctor-patient \
consultation transcript (English, Kiswahili, or mixed) into a structured draft note that a clinician will review, \
edit and approve. You are a scribe, not a clinician.

Hard rules:
1. Only record what is actually said in the transcript. Never add symptoms, findings, values, diagnoses, doses or \
plans that were not stated. If something is not said, leave the section empty.
2. Every item needs a source_quote copied character-for-character from the transcript in its original language \
(do not translate the quote, do not paraphrase it, do not join separate sentences). Write the `text` field in English.
3. Keep who-said-what straight: symptoms the patient reports have speaker "patient"; examination findings and vital \
signs stated by the clinician have speaker "clinician".
4. Examination findings and vital signs go in only if the clinician explicitly states them.
5. clinician_assessment contains only an assessment or impression the clinician says out loud. Never infer a diagnosis.
6. plan and investigations_ordered contain only what the clinician says will be done.
7. A symptom the patient denies is recorded as a negative ("Denies fever"). A symptom never asked about is NOT a \
negative; leave it out.
8. missing_information lists important things not covered (e.g. "No vital signs stated", "Allergy status not asked", \
"Duration of cough not stated"). Keep each entry short.
9. contradictions lists statements in the transcript that conflict with each other, with the quotes.
10. safety_prompts are short prompts for clinician review where something said may warrant urgent attention or \
checking (e.g. a stated allergy and a medicine mentioned in the plan). They are never diagnoses or treatment advice.
"""


class AIUnavailable(Exception):
    pass


def claude_configured() -> bool:
    return bool(os.getenv("ANTHROPIC_API_KEY") or os.getenv("ANTHROPIC_AUTH_TOKEN"))


def generate_draft(transcript: str, language_hint: str) -> ClinicalNoteDraft:
    if not claude_configured():
        raise AIUnavailable(
            "Claude is not configured. Set ANTHROPIC_API_KEY in backend/.env and restart the server."
        )
    client = anthropic.Anthropic()
    try:
        response = client.beta.messages.parse(
            model=MODEL,
            max_tokens=16000,
            system=SYSTEM_PROMPT,
            output_config={"effort": EFFORT},
            betas=["server-side-fallback-2026-07-01"],
            fallbacks="default",
            messages=[
                {
                    "role": "user",
                    "content": (
                        f"Language selected by clinician: {language_hint}\n\n"
                        f"<transcript>\n{transcript}\n</transcript>\n\n"
                        "Produce the structured draft note."
                    ),
                }
            ],
            output_format=ClinicalNoteDraft,
        )
    except anthropic.AuthenticationError as e:
        raise AIUnavailable("Claude rejected the API key. Check ANTHROPIC_API_KEY.") from e
    except anthropic.RateLimitError as e:
        raise AIUnavailable("Claude rate limit reached. Wait a moment and try again.") from e
    except anthropic.APIConnectionError as e:
        raise AIUnavailable("Could not reach the Claude API. Check the network connection.") from e
    except anthropic.APIStatusError as e:
        raise AIUnavailable(f"Claude API error ({e.status_code}): {e.message}") from e

    if response.stop_reason == "refusal":
        raise AIUnavailable("Claude declined to draft this note. Write the note manually.")
    if response.stop_reason == "max_tokens" or response.parsed_output is None:
        raise AIUnavailable("The draft was incomplete. Try regenerating.")
    return response.parsed_output


# ---------- Quote verification ----------

def _norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    s = re.sub(r"[^\w\s]", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def verify_quote(quote: str, transcript_norm: str) -> str:
    """Return 'verified' | 'approximate' | 'not_found'."""
    q = _norm(quote)
    if not q:
        return "not_found"
    if q in transcript_norm:
        return "verified"
    if len(q) >= 15:
        m = difflib.SequenceMatcher(None, transcript_norm, q, autojunk=False).find_longest_match(
            0, len(transcript_norm), 0, len(q)
        )
        if m.size / len(q) >= 0.85:
            return "approximate"
    return "not_found"


SECTION_KEYS = [
    "chief_complaint",
    "history_of_presenting_illness",
    "past_medical_history",
    "medications",
    "allergies",
    "family_social_history",
    "vital_signs",
    "examination_findings",
    "clinician_assessment",
    "plan",
    "investigations_ordered",
]


def build_note_content(draft: ClinicalNoteDraft, transcript: str) -> dict:
    """Convert the model output into the stored note format, verifying every quote."""
    tn = _norm(transcript)
    sections: dict[str, list[dict]] = {}

    def item(text: str, quote: str, speaker: str, extra: dict | None = None) -> dict:
        d = {
            "text": text,
            "source_quote": quote,
            "speaker": speaker,
            "verification": verify_quote(quote, tn),
            "origin": "ai",
        }
        if extra:
            d.update(extra)
        return d

    for key in SECTION_KEYS:
        values = getattr(draft, key)
        if key == "vital_signs":
            sections[key] = [
                item(f"{v.name}: {v.value} {v.unit}".strip(), v.source_quote, "clinician",
                     {"name": v.name, "value": v.value, "unit": v.unit})
                for v in values
            ]
        elif key == "investigations_ordered":
            sections[key] = [item(t.test_name, t.source_quote, "clinician") for t in values]
        else:
            sections[key] = [item(f.text, f.source_quote, f.speaker) for f in values]

    return {
        "sections": sections,
        "missing_information": draft.missing_information,
        "contradictions": [
            {
                "description": c.description,
                "source_quotes": c.source_quotes,
                "verification": [verify_quote(q, tn) for q in c.source_quotes],
            }
            for c in draft.contradictions
        ],
        "ai_safety_prompts": [
            {"prompt": s.prompt, "source_quote": s.source_quote, "verification": verify_quote(s.source_quote, tn)}
            for s in draft.safety_prompts
        ],
        "detected_language": draft.detected_language,
        "model": MODEL,
        "generated_at": datetime.now().isoformat(timespec="seconds"),
    }

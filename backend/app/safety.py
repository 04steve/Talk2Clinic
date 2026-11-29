"""Deterministic (rule-based) safety prompts.

These run without AI so they are predictable and explainable. Each alert
states its source. They are prompts for clinician review, never diagnoses.
"""

import re

# Allergy term -> words that indicate a drug in that class.
ALLERGY_CLASSES: dict[str, list[str]] = {
    "penicillin": ["penicillin", "amoxicillin", "amoxil", "ampicillin", "augmentin", "flucloxacillin",
                   "cloxacillin", "benzylpenicillin"],
    "sulfa": ["sulfa", "sulphonamide", "sulfamethoxazole", "septrin", "cotrimoxazole", "co-trimoxazole"],
    "nsaids": ["nsaid", "ibuprofen", "brufen", "diclofenac", "aspirin", "naproxen", "indomethacin"],
    "aspirin": ["aspirin", "acetylsalicylic"],
    "codeine": ["codeine"],
    "chloroquine": ["chloroquine"],
}

# Phrases (English + Kiswahili) that may warrant urgent clinical assessment.
RED_FLAGS: list[tuple[str, str]] = [
    ("chest pain", "Chest pain"),
    ("maumivu ya kifua", "Chest pain (maumivu ya kifua)"),
    ("difficulty breathing", "Difficulty breathing"),
    ("shortness of breath", "Shortness of breath"),
    ("kupumua kwa shida", "Difficulty breathing (kupumua kwa shida)"),
    ("coughing blood", "Coughing blood"),
    ("coughing up blood", "Coughing blood"),
    ("kukohoa damu", "Coughing blood (kukohoa damu)"),
    ("fainted", "Fainting"),
    ("kuzimia", "Fainting (kuzimia)"),
    ("seizure", "Seizure"),
    ("degedege", "Seizure (degedege)"),
    ("blood in stool", "Blood in stool"),
    ("damu kwenye choo", "Blood in stool (damu kwenye choo)"),
    ("vomiting blood", "Vomiting blood"),
    ("kutapika damu", "Vomiting blood (kutapika damu)"),
    ("suicid", "Thoughts of self-harm"),
    ("kujiua", "Thoughts of self-harm (kujiua)"),
    ("worst headache", "Severe sudden headache"),
    ("stiff neck", "Neck stiffness"),
]


NEGATION = re.compile(r"\b(no|not|denies|denied|without|never|hakuna|sina|hana|bila)\b")


def _affirmed(sentence_lower: str, phrase: str) -> bool:
    """True if the phrase is stated, not asked about or negated.

    Skips questions ("Any chest pain?") and phrases with a negation word just
    before them ("but no difficulty breathing", "hakuna maumivu ya kifua").
    """
    body = re.sub(r"^\s*[\w\s.]{0,20}:\s*", "", sentence_lower)  # drop "Doctor:" / "Mgonjwa:" prefix
    if body.rstrip().endswith("?"):
        return False
    idx = body.find(phrase)
    if idx < 0:
        return False
    window = body[max(0, idx - 25):idx]
    return not NEGATION.search(window)


def _sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip() for p in parts if p.strip()]


def rule_alerts(transcript: str, patient_allergies: list[str], note_sections: dict) -> list[dict]:
    alerts: list[dict] = []
    sentences = _sentences(transcript)

    # 1. Recorded allergies vs. medicines mentioned in the consultation.
    for allergy in patient_allergies:
        terms = ALLERGY_CLASSES.get(allergy.strip().lower(), [allergy.strip().lower()])
        for s in sentences:
            low = s.lower()
            hit = next((t for t in terms if re.search(rf"\b{re.escape(t)}\b", low)), None)
            if hit:
                alerts.append({
                    "type": "allergy",
                    "severity": "high",
                    "message": f"The patient's record lists an allergy to {allergy}. "
                               f"The consultation mentions \"{hit}\". Please review.",
                    "source": "Patient record (allergies) + transcript",
                    "source_quote": s,
                })
    if patient_allergies:
        alerts.append({
            "type": "allergy_info",
            "severity": "info",
            "message": "Recorded allergies: " + ", ".join(patient_allergies),
            "source": "Patient record",
            "source_quote": None,
        })

    # 2. Red-flag symptoms mentioned in the transcript.
    seen = set()
    for s in sentences:
        low = s.lower()
        for phrase, label in RED_FLAGS:
            if label not in seen and phrase in low and _affirmed(low, phrase):
                seen.add(label)
                alerts.append({
                    "type": "red_flag",
                    "severity": "high",
                    "message": f"{label} was mentioned and may need urgent clinical assessment. "
                               "A prompt for review, not a diagnosis.",
                    "source": "Transcript keyword rule",
                    "source_quote": s,
                })

    # 3. Missing vital signs.
    if not note_sections.get("vital_signs"):
        alerts.append({
            "type": "missing_vitals",
            "severity": "medium",
            "message": "No vital signs were stated in the consultation.",
            "source": "Note completeness rule",
            "source_quote": None,
        })

    # 4. AI items whose quote could not be found in the transcript.
    unverified = sum(
        1 for items in note_sections.values() for it in items
        if it.get("origin") == "ai" and it.get("verification") == "not_found"
    )
    if unverified:
        alerts.append({
            "type": "unverified",
            "severity": "high",
            "message": f"{unverified} AI item(s) could not be matched to the transcript. "
                       "Check them, then edit or delete them before approval.",
            "source": "Quote verification",
            "source_quote": None,
        })

    return alerts

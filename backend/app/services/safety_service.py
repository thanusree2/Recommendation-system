"""Safety-first symptom screening (rules, not diagnosis).

Design principles:

* Red-flag patterns (e.g. chest pain, stroke signs) always take precedence.
* Negated phrases ("no chest pain") do not trigger a warning.
* The output is a *screening suggestion* with next steps, never a diagnosis.
* Every urgency level encourages professional care when appropriate.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

URGENCIES = ("low", "moderate", "high", "emergency")
_RANK = {name: index for index, name in enumerate(URGENCIES)}

DISCLAIMER = (
    "This screening is informational and not a diagnosis. It cannot rule out "
    "serious illness. When in doubt, seek professional medical care."
)

EMERGENCY_WARNING = (
    "This may be a medical emergency. Call your local emergency number or go to "
    "the nearest emergency department now. Do not wait for an online result."
)

_NEXT_STEPS: dict[str, list[str]] = {
    "emergency": [
        "Call your local emergency number or go to the nearest emergency department now.",
        "Do not drive yourself if you feel very unwell.",
        "Ask someone to stay with you until help arrives.",
    ],
    "high": [
        "Contact a clinician or urgent care service today.",
        "Go to an emergency department if symptoms worsen or new warning signs appear.",
        "Keep a note of when symptoms started and what makes them better or worse.",
    ],
    "moderate": [
        "Book an appointment with a clinician.",
        "Monitor your symptoms and note any changes.",
        "Seek urgent help if severe or emergency warning signs appear.",
    ],
    "low": [
        "Rest, hydrate, and monitor your symptoms.",
        "Consult a clinician if symptoms persist, worsen, or worry you.",
        "Follow trusted public-health guidance for your situation.",
    ],
}


@dataclass(frozen=True)
class SafetyRule:
    rule_id: str
    label: str
    urgency: str
    phrases: tuple[str, ...]
    specialty: str | None = None


RULES: tuple[SafetyRule, ...] = (
    # ------------------------------------------------------------- emergency
    SafetyRule(
        "chest_pain",
        "Chest pain or pressure",
        "emergency",
        ("chest pain", "chest pressure", "chest tightness", "crushing chest pain"),
        "Cardiology",
    ),
    SafetyRule(
        "breathing",
        "Severe breathing difficulty",
        "emergency",
        ("shortness of breath", "short of breath", "difficulty breathing",
         "cannot breathe", "can't breathe", "gasping for air"),
        "Pulmonology",
    ),
    SafetyRule(
        "stroke",
        "Possible stroke warning signs",
        "emergency",
        ("face drooping", "facial droop", "arm weakness", "slurred speech",
         "sudden weakness", "difficulty speaking", "sudden numbness"),
        "Neurology",
    ),
    SafetyRule(
        "consciousness",
        "Loss of consciousness or seizure",
        "emergency",
        ("loss of consciousness", "passed out", "unconscious", "seizure",
         "convulsion", "unresponsive"),
        "Neurology",
    ),
    SafetyRule(
        "bleeding",
        "Severe bleeding",
        "emergency",
        ("severe bleeding", "heavy bleeding", "bleeding heavily",
         "coughing blood", "vomiting blood"),
        None,
    ),
    SafetyRule(
        "mental_health",
        "Thoughts of self-harm or suicide",
        "emergency",
        ("suicidal thoughts", "suicide", "self harm", "self-harm",
         "want to die", "end my life"),
        "Psychiatry",
    ),
    SafetyRule(
        "anaphylaxis",
        "Severe allergic reaction",
        "emergency",
        ("anaphylaxis", "severe allergic reaction", "throat swelling",
         "swollen tongue"),
        None,
    ),
    SafetyRule(
        "headache_red_flag",
        "Sudden severe headache",
        "emergency",
        ("sudden severe headache", "worst headache of my life",
         "thunderclap headache"),
        "Neurology",
    ),
    # ------------------------------------------------------------------ high
    SafetyRule(
        "high_fever",
        "High fever",
        "high",
        ("high fever", "fever above 103", "fever of 103", "fever of 104",
         "fever 104"),
        None,
    ),
    SafetyRule(
        "severe_abdomen",
        "Severe abdominal pain",
        "high",
        ("severe abdominal pain", "severe stomach pain", "severe belly pain"),
        "Gastroenterology",
    ),
    SafetyRule(
        "dehydration",
        "Possible dehydration or persistent vomiting",
        "high",
        ("persistent vomiting", "cannot keep fluids down",
         "can't keep fluids down", "signs of dehydration"),
        None,
    ),
    SafetyRule(
        "confusion",
        "New confusion",
        "high",
        ("new confusion", "suddenly confused", "confusion"),
        "Neurology",
    ),
    SafetyRule(
        "pregnancy_bleeding",
        "Bleeding during pregnancy",
        "high",
        ("pregnancy bleeding", "vaginal bleeding in pregnancy"),
        "Obstetrics",
    ),
    SafetyRule(
        "vision_loss",
        "Sudden vision loss",
        "high",
        ("sudden vision loss", "lost my vision", "cannot see"),
        "Ophthalmology",
    ),
    # -------------------------------------------------------------- moderate
    SafetyRule(
        "fever",
        "Fever",
        "moderate",
        ("fever", "temperature"),
        None,
    ),
    SafetyRule(
        "vomiting",
        "Vomiting or diarrhoea",
        "moderate",
        ("vomiting", "throwing up", "diarrhea", "diarrhoea"),
        "Gastroenterology",
    ),
    SafetyRule(
        "abdominal",
        "Abdominal pain",
        "moderate",
        ("abdominal pain", "stomach pain", "belly pain"),
        "Gastroenterology",
    ),
    SafetyRule(
        "rash",
        "Rash or skin change",
        "moderate",
        ("rash", "hives", "skin reaction"),
        "Dermatology",
    ),
    SafetyRule(
        "dizziness",
        "Dizziness",
        "moderate",
        ("dizziness", "dizzy", "lightheaded", "light-headed"),
        None,
    ),
    SafetyRule(
        "urinary",
        "Urinary symptoms",
        "moderate",
        ("burning urination", "painful urination", "urinary pain"),
        "Urology",
    ),
    SafetyRule(
        "ear",
        "Ear pain",
        "moderate",
        ("ear pain", "earache"),
        "Otolaryngology",
    ),
    # ------------------------------------------------------------------- low
    SafetyRule(
        "cold",
        "Cold-like symptoms",
        "low",
        ("runny nose", "stuffy nose", "sneezing", "sore throat"),
        None,
    ),
    SafetyRule(
        "cough",
        "Cough",
        "low",
        ("cough",),
        None,
    ),
    SafetyRule(
        "headache",
        "Headache",
        "low",
        ("headache", "mild headache"),
        None,
    ),
    SafetyRule(
        "fatigue",
        "Fatigue",
        "low",
        ("fatigue", "tiredness", "feeling tired"),
        None,
    ),
)

_NEGATION_RE = re.compile(r"\b(no|not|without|denies|denied|never)\b", re.I)
# Negation only applies inside its own clause.  A contrast conjunction or
# punctuation starts a new clause, so "no chest pain but difficulty breathing"
# must still flag the breathing difficulty.  "and"/"or" are intentionally NOT
# boundaries: "no chest pain or shortness of breath" negates both.
_CLAUSE_BOUNDARY_RE = re.compile(
    r"[.;!?,]|\b(?:but|however|although|though|yet)\b", re.I
)


@lru_cache
def _phrase_re(phrase: str) -> re.Pattern[str]:
    body = r"\s+".join(re.escape(part) for part in phrase.split())
    return re.compile(rf"\b{body}\b", re.I)


def _is_negated(text: str, start: int) -> bool:
    window = text[max(0, start - 60) : start]
    boundary = None
    for match in _CLAUSE_BOUNDARY_RE.finditer(window):
        boundary = match
    if boundary is not None:
        window = window[boundary.end() :]
    return bool(_NEGATION_RE.search(window))


def _matched_rules(text: str) -> list[SafetyRule]:
    matched: list[SafetyRule] = []
    for rule in RULES:
        for phrase in rule.phrases:
            hit = any(
                not _is_negated(text, match.start())
                for match in _phrase_re(phrase).finditer(text)
            )
            if hit:
                matched.append(rule)
                break
    return matched


@dataclass
class AssessmentResult:
    urgency: str
    concerns: list[str]
    recommended_specialty: str
    next_steps: list[str]
    emergency_warning: str | None
    disclaimer: str


def assess_symptoms(text: str, *, severity: str | None = None) -> AssessmentResult:
    cleaned = " ".join(text.lower().split())
    matched = _matched_rules(cleaned)

    urgency = "low"
    for rule in matched:
        if _RANK[rule.urgency] > _RANK[urgency]:
            urgency = rule.urgency

    if severity and severity.strip().lower() in {"severe", "very severe", "extreme"}:
        if urgency == "low":
            urgency = "moderate"
        elif urgency == "moderate":
            urgency = "high"

    ordered = sorted(matched, key=lambda rule: _RANK[rule.urgency], reverse=True)
    concerns = list(dict.fromkeys(rule.label for rule in ordered))[:8]

    specialty = "General Medicine"
    for rule in ordered:
        if rule.specialty:
            specialty = rule.specialty
            break

    return AssessmentResult(
        urgency=urgency,
        concerns=concerns,
        recommended_specialty=specialty,
        next_steps=list(_NEXT_STEPS[urgency]),
        emergency_warning=EMERGENCY_WARNING if urgency == "emergency" else None,
        disclaimer=DISCLAIMER,
    )


def emergency_warning_for(urgency: str) -> str | None:
    return EMERGENCY_WARNING if urgency == "emergency" else None

"""Heuristic medical-parameter parsing.

This deliberately stays a *transparent regex extractor*, not a diagnostic
engine.  Every extracted value is marked ``needs_review=True`` and must be
confirmed by the user/clinician.  No reference-range interpretation or risk
score is produced here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_UNIT_MAP = {
    "mg/dl": "mg/dL",
    "mmol/l": "mmol/L",
    "g/dl": "g/dL",
    "g/l": "g/L",
    "%": "%",
    "mmhg": "mmHg",
    "miu/l": "mIU/L",
    "ng/ml": "ng/mL",
    "umol/l": "µmol/L",
}


@dataclass(frozen=True)
class ParsedParameter:
    test_name: str
    value: str
    unit: str | None
    confidence: float
    needs_review: bool = True

    def to_fields(self) -> dict:
        return {
            "test_name": self.test_name,
            "value": self.value,
            "unit": self.unit,
            "confidence": self.confidence,
            "needs_review": self.needs_review,
        }


def _unit(raw: str | None) -> str | None:
    if not raw:
        return None
    key = raw.replace(" ", "").lower()
    return _UNIT_MAP.get(key, raw.strip())


_NUM = r"(\d{1,4}(?:\.\d+)?)"
_CONC = r"(mg\s*/\s*dl|mmol\s*/\s*l)"

_SIMPLE_PATTERNS: list[tuple[str, str]] = [
    ("HbA1c", rf"(?i)\b(?:hba1c|a1c|glycated\s+hemoglobin)\b[^0-9]{{0,20}}{_NUM}\s*(%)?"),
    (
        "Fasting glucose",
        rf"(?i)\b(?:fasting\s+)?(?:blood\s+)?glucose\b[^0-9]{{0,20}}{_NUM}\s*{_CONC}?",
    ),
    (
        "Total cholesterol",
        rf"(?i)\btotal\s+cholesterol\b[^0-9]{{0,20}}{_NUM}\s*{_CONC}?",
    ),
    ("LDL cholesterol", rf"(?i)\bldl(?:\s+cholesterol)?\b[^0-9]{{0,20}}{_NUM}\s*{_CONC}?"),
    ("HDL cholesterol", rf"(?i)\bhdl(?:\s+cholesterol)?\b[^0-9]{{0,20}}{_NUM}\s*{_CONC}?"),
    (
        "Triglycerides",
        rf"(?i)\btriglycerides\b[^0-9]{{0,20}}{_NUM}\s*{_CONC}?",
    ),
    (
        "Hemoglobin",
        rf"(?i)\b(?:hemoglobin|haemoglobin|hb)\b[^0-9]{{0,20}}{_NUM}\s*(g\s*/\s*dl|g\s*/\s*l)?",
    ),
    (
        "Creatinine",
        rf"(?i)\bcreatinine\b[^0-9]{{0,20}}{_NUM}\s*(mg\s*/\s*dl|umol\s*/\s*l)?",
    ),
    ("TSH", rf"(?i)\btsh\b[^0-9]{{0,20}}{_NUM}\s*(miu\s*/\s*l)?"),
    (
        "Vitamin D",
        rf"(?i)\b(?:vitamin\s*d|25-oh\s*vitamin\s*d)\b[^0-9]{{0,20}}{_NUM}\s*(ng\s*/\s*ml)?",
    ),
]

_BP_PATTERN = re.compile(
    r"(?i)\b(?:blood\s+pressure|bp)\b[^0-9]{0,20}(\d{2,3})\s*/\s*(\d{2,3})\s*(mmhg)?"
)


def parse_parameters(
    text: str, *, base_confidence: float = 0.9
) -> list[ParsedParameter]:
    if not text:
        return []

    found: list[ParsedParameter] = []
    seen: set[tuple[str, str]] = set()

    bp = _BP_PATTERN.search(text)
    if bp:
        value = f"{bp.group(1)}/{bp.group(2)}"
        found.append(
            ParsedParameter(
                test_name="Blood pressure",
                value=value,
                unit=_unit(bp.group(3) or "mmHg"),
                confidence=base_confidence,
            )
        )
        seen.add(("Blood pressure", value))

    for name, pattern in _SIMPLE_PATTERNS:
        match = re.search(pattern, text)
        if not match:
            continue
        value = match.group(1)
        raw_unit = match.group(2) if match.lastindex and match.lastindex >= 2 else None
        key = (name, value)
        if key in seen:
            continue
        seen.add(key)
        found.append(
            ParsedParameter(
                test_name=name,
                value=value,
                unit=_unit(raw_unit),
                confidence=base_confidence,
            )
        )

    return found

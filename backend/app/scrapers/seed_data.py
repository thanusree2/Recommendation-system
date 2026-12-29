"""Synthetic demo healthcare resources.

Every record is clearly labelled ``synthetic_demo``.  Names contain "Demo",
content is generic educational text, and no real doctor, hospital, rating, or
contact detail is invented.  This lets the platform be demonstrated end-to-end
without presenting fabricated information as fact.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Any

# Allow running as ``python -m app.scrapers.seed_data`` from ``backend/``
# while importing the sibling ``recommendation_engine`` package at the repo root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from sqlalchemy import func, select  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.models.resource import (  # noqa: E402
    HealthcareResource,
    ProviderAffiliation,
    ResourceSource,
)
from app.services.embedding_service import get_embedder  # noqa: E402

DEMO_SOURCE_NAME = "Synthetic demo dataset (not medical advice)"
DEMO_SOURCE_ATTRIBUTION = "Generated locally for development and testing."

SYNTHETIC_RESOURCES: list[dict[str, Any]] = [
    {
        "external_id": "demo-article-blood-pressure",
        "resource_type": "article",
        "title": "Understanding Blood Pressure",
        "summary": "A plain-language overview of systolic and diastolic readings.",
        "body": (
            "Blood pressure is written as two numbers. The first measures pressure "
            "when the heart beats and the second measures pressure between beats. "
            "Consistently high readings may be called hypertension. A clinician can "
            "interpret your readings and discuss lifestyle and treatment options."
        ),
        "specialty": "Cardiology",
        "language": "en",
        "tags": ["blood pressure", "hypertension", "heart health", "prevention"],
    },
    {
        "external_id": "demo-article-diabetes",
        "resource_type": "article",
        "title": "Managing Type 2 Diabetes",
        "summary": "Everyday habits that support healthy blood sugar levels.",
        "body": (
            "Type 2 diabetes management often combines regular activity, balanced "
            "meals, monitoring, and prescribed medication. Small, consistent changes "
            "can help. Work with a clinician before changing medication or diet."
        ),
        "specialty": "Endocrinology",
        "language": "en",
        "tags": ["diabetes", "blood sugar", "nutrition", "exercise"],
    },
    {
        "external_id": "demo-article-emergency",
        "resource_type": "article",
        "title": "When to Seek Emergency Care",
        "summary": "Warning signs that need urgent, in-person medical help.",
        "body": (
            "Chest pain, sudden weakness on one side, difficulty speaking, severe "
            "breathing difficulty, or heavy bleeding can be emergencies. Call your "
            "local emergency number instead of waiting. This demo article is not a "
            "substitute for professional triage."
        ),
        "specialty": "Emergency Medicine",
        "language": "en",
        "tags": ["emergency", "chest pain", "stroke", "warning signs"],
    },
    {
        "external_id": "demo-article-asthma",
        "resource_type": "article",
        "title": "Asthma Action Plans",
        "summary": "Why a written asthma plan helps manage symptoms.",
        "body": (
            "An asthma action plan records your usual medicines, what to do when "
            "symptoms worsen, and when to get urgent help. Review it with your care "
            "team so instructions reflect your own condition."
        ),
        "specialty": "Pulmonology",
        "language": "en",
        "tags": ["asthma", "respiratory", "breathing", "prevention"],
    },
    {
        "external_id": "demo-nutrition-heart",
        "resource_type": "nutrition",
        "title": "Heart-Healthy Eating Basics",
        "summary": "Simple food choices for heart and blood-pressure health.",
        "body": (
            "Meals rich in vegetables, fruit, whole grains, legumes, and unsalted "
            "nuts can support heart health. Reducing added salt and highly processed "
            "foods is a common goal. Individual advice depends on your health."
        ),
        "specialty": "Nutrition",
        "language": "en",
        "tags": ["nutrition", "diet", "heart health", "blood pressure", "sodium"],
    },
    {
        "external_id": "demo-nutrition-iron",
        "resource_type": "nutrition",
        "title": "Iron-Rich Foods",
        "summary": "Food sources of iron and habits that aid absorption.",
        "body": (
            "Iron is found in foods such as lentils, beans, leafy greens, and some "
            "meats. Pairing plant iron with vitamin C can improve absorption. Ask a "
            "clinician before taking supplements."
        ),
        "specialty": "Nutrition",
        "language": "en",
        "tags": ["nutrition", "iron", "anaemia", "diet"],
    },
    {
        "external_id": "demo-nutrition-low-sodium",
        "resource_type": "nutrition",
        "title": "Low-Sodium Cooking Tips",
        "summary": "Practical ways to reduce salt without losing flavour.",
        "body": (
            "Use herbs, citrus, garlic, and spices instead of extra salt. Rinse canned "
            "foods, compare labels, and cook more meals at home. People with certain "
            "conditions should follow clinician advice on salt intake."
        ),
        "specialty": "Nutrition",
        "language": "en",
        "tags": ["nutrition", "sodium", "blood pressure", "cooking"],
    },
    {
        "external_id": "demo-fitness-walking",
        "resource_type": "fitness",
        "title": "Safe Walking Plan for Beginners",
        "summary": "A gradual walking routine for general fitness.",
        "body": (
            "Start with short, comfortable walks and increase duration slowly. Wear "
            "supportive shoes and stay hydrated. Stop and seek advice if you develop "
            "chest pain, dizziness, or unusual breathlessness."
        ),
        "specialty": "General Medicine",
        "language": "en",
        "tags": ["fitness", "walking", "exercise", "heart health"],
    },
    {
        "external_id": "demo-fitness-stretching",
        "resource_type": "fitness",
        "title": "Simple Home Stretching Routine",
        "summary": "Gentle mobility movements for stiff muscles.",
        "body": (
            "Move slowly into each stretch without bouncing, and breathe steadily. "
            "Stop if a movement causes sharp pain. People with injuries or recent "
            "surgery should ask a clinician or physiotherapist first."
        ),
        "specialty": "Physiotherapy",
        "language": "en",
        "tags": ["fitness", "stretching", "mobility", "recovery"],
    },
    {
        "external_id": "demo-fitness-post-surgery",
        "resource_type": "fitness",
        "title": "Post-Surgery Gentle Mobility",
        "summary": "General recovery movement guidance to discuss with your care team.",
        "body": (
            "After surgery, gentle movement may help recovery, but timing depends on "
            "the procedure and your clinician's instructions. This demo resource "
            "encourages asking your care team before starting any routine."
        ),
        "specialty": "Physiotherapy",
        "language": "en",
        "tags": ["recovery", "mobility", "fitness", "post-surgery"],
    },
    {
        "external_id": "demo-video-hypertension",
        "resource_type": "video",
        "title": "Video: What Is Hypertension?",
        "summary": "A demo video entry about high blood pressure.",
        "body": (
            "This synthetic demo entry represents a short educational video about "
            "hypertension and heart health. It is a placeholder, not a specific real "
            "video recommendation."
        ),
        "specialty": "Cardiology",
        "language": "en",
        "video_url": "https://www.youtube.com/results?search_query=what+is+hypertension",
        "tags": ["video", "hypertension", "blood pressure", "heart health"],
    },
    {
        "external_id": "demo-video-stroke",
        "resource_type": "video",
        "title": "Video: Recognising Stroke Warning Signs",
        "summary": "A demo video entry about stroke warning signs.",
        "body": (
            "This synthetic demo entry represents an educational video about stroke "
            "warning signs. It is a placeholder, not a specific real video."
        ),
        "specialty": "Neurology",
        "language": "en",
        "video_url": "https://www.youtube.com/results?search_query=stroke+warning+signs",
        "tags": ["video", "stroke", "emergency", "warning signs"],
    },
    {
        "external_id": "demo-hospital-general",
        "resource_type": "hospital",
        "title": "Demo General Hospital",
        "summary": "Synthetic hospital listing for interface demonstration.",
        "body": (
            "This is a fabricated demo hospital record used to test directory and "
            "recommendation features. It does not represent a real facility."
        ),
        "specialty": "General Medicine",
        "address": "Demo address, Pune",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "booking_url": "https://example.invalid/demo/booking/demo-hospital-general",
        "accepting_new_patients": True,
        "language": "en",
        "tags": ["hospital", "general medicine", "Pune"],
    },
    {
        "external_id": "demo-clinic-community",
        "resource_type": "clinic",
        "title": "Demo Community Clinic",
        "summary": "Synthetic community clinic listing for interface demonstration.",
        "body": (
            "This is a fabricated demo clinic record used to test directory features. "
            "It does not represent a real clinic."
        ),
        "specialty": "Family Medicine",
        "address": "Demo address, Pune",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "booking_url": "https://example.invalid/demo/booking/demo-clinic-community",
        "accepting_new_patients": True,
        "language": "en",
        "tags": ["clinic", "family medicine", "Pune"],
    },
    {
        "external_id": "demo-doctor-cardiology",
        "resource_type": "doctor",
        "title": "Dr. Demo Sharma (sample profile)",
        "summary": "Synthetic cardiology profile for interface demonstration.",
        "body": (
            "This is a fabricated demo doctor profile used to test search and "
            "recommendations. No real person, rating, or credential is represented."
        ),
        "specialty": "Cardiology",
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "booking_url": "https://example.invalid/demo/booking/demo-doctor-cardiology",
        "accepting_new_patients": True,
        "language": "en",
        "tags": ["doctor", "cardiology", "heart health", "Pune"],
    },
    {
        "external_id": "demo-article-hydration",
        "resource_type": "article",
        "title": "Staying Hydrated",
        "summary": "General notes on fluids and hydration.",
        "body": (
            "Fluid needs vary with activity, weather, and health conditions. Water is "
            "usually a good default. People with heart or kidney conditions may need "
            "specific fluid advice from a clinician."
        ),
        "specialty": "General Medicine",
        "language": "en",
        "tags": ["hydration", "wellness", "prevention"],
    },
]


def _demo_doctor(
    external_id: str,
    title: str,
    specialty: str,
    focus: str,
    tags: list[str],
) -> dict[str, Any]:
    return {
        "external_id": external_id,
        "resource_type": "doctor",
        "title": title,
        "summary": f"Synthetic {specialty} profile for {focus}.",
        "body": (
            f"This is a fabricated demo {specialty} profile used to test the "
            f"directory, recommendation, and booking features. It focuses on "
            f"{focus}. No real person, rating, or credential is represented."
        ),
        "specialty": specialty,
        "city": "Pune",
        "state": "Maharashtra",
        "country": "India",
        "booking_url": f"https://example.invalid/demo/booking/{external_id}",
        "accepting_new_patients": True,
        "language": "en",
        "tags": tags,
    }


SYNTHETIC_RESOURCES.extend(
    [
        _demo_doctor(
            "demo-doctor-general",
            "Dr. Demo Rao",
            "General Medicine",
            "fever, infections, coughs, and preventive care",
            ["doctor", "general medicine", "fever", "infection", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-dermatology",
            "Dr. Demo Iyer",
            "Dermatology",
            "skin rash, acne, eczema, and hair concerns",
            ["doctor", "dermatology", "skin", "rash", "acne", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-endocrinology",
            "Dr. Demo Kapoor",
            "Endocrinology",
            "diabetes, HbA1c, blood sugar, and thyroid problems",
            ["doctor", "endocrinology", "diabetes", "thyroid", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-pulmonology",
            "Dr. Demo Nair",
            "Pulmonology",
            "asthma, breathing difficulty, cough, and COPD",
            ["doctor", "pulmonology", "asthma", "breathing", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-gastroenterology",
            "Dr. Demo Desai",
            "Gastroenterology",
            "stomach pain, acidity, digestion, and liver health",
            ["doctor", "gastroenterology", "stomach", "liver", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-neurology",
            "Dr. Demo Joshi",
            "Neurology",
            "headache, migraine, seizures, and stroke follow-up",
            ["doctor", "neurology", "headache", "migraine", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-nephrology",
            "Dr. Demo Menon",
            "Nephrology",
            "kidney health, creatinine, and blood pressure-related kidney care",
            ["doctor", "nephrology", "kidney", "creatinine", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-hematology",
            "Dr. Demo Gupta",
            "Hematology",
            "anaemia, hemoglobin, platelets, and blood disorders",
            ["doctor", "hematology", "hemoglobin", "anemia", "Pune"],
        ),
        _demo_doctor(
            "demo-doctor-orthopaedics",
            "Dr. Demo Patil",
            "Orthopaedics",
            "bone, joint, arthritis, and back pain concerns",
            ["doctor", "orthopaedics", "bone", "joint", "Pune"],
        ),
    ]
)

SYNTHETIC_RESOURCES.extend(
    [
        {
            "external_id": "demo-video-blood-sugar",
            "resource_type": "video",
            "title": "Demo Video: Understanding Blood Sugar",
            "summary": (
                "Synthetic explainer about HbA1c, glucose readings, and diabetes "
                "basics."
            ),
            "body": (
                "This placeholder video description covers blood sugar, HbA1c, "
                "glucose, and diabetes education. It is not a real video and is "
                "not medical advice."
            ),
            "specialty": "Endocrinology",
            "language": "en",
            "video_url": (
                "https://www.youtube.com/results?search_query=blood+sugar+basics"
            ),
            "tags": ["video", "diabetes", "blood sugar", "HbA1c"],
        },
        {
            "external_id": "demo-video-cholesterol",
            "resource_type": "video",
            "title": "Demo Video: Cholesterol and Heart Health",
            "summary": (
                "Synthetic explainer about cholesterol, LDL, and heart health."
            ),
            "body": (
                "This placeholder video description discusses cholesterol, LDL, "
                "blood pressure, and heart health. It is not a real video and is "
                "not medical advice."
            ),
            "specialty": "Cardiology",
            "language": "en",
            "video_url": (
                "https://www.youtube.com/results?search_query=cholesterol+heart"
            ),
            "tags": ["video", "cholesterol", "heart health", "blood pressure"],
        },
        {
            "external_id": "demo-video-asthma",
            "resource_type": "video",
            "title": "Demo Video: Breathing and Asthma Basics",
            "summary": "Synthetic explainer about asthma and breathing symptoms.",
            "body": (
                "This placeholder video description covers asthma, breathing, and "
                "when to seek care. It is not a real video and is not medical "
                "advice."
            ),
            "specialty": "Pulmonology",
            "language": "en",
            "video_url": (
                "https://www.youtube.com/results?search_query=asthma+basics"
            ),
            "tags": ["video", "asthma", "breathing", "lungs"],
        },
    ]
)

SYNTHETIC_AFFILIATIONS: list[dict[str, Any]] = [
    {
        "doctor_external_id": "demo-doctor-cardiology",
        "facility_external_id": "demo-hospital-general",
        "department": "Cardiology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Mon/Wed/Fri, 10:00-13:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-cardiology",
        "facility_external_id": "demo-clinic-community",
        "department": "Cardiology",
        "role": "Visiting Consultant",
        "is_primary": False,
        "schedule_notes": "Sat, 09:00-11:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-general",
        "facility_external_id": "demo-clinic-community",
        "department": "General Medicine",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Mon-Sat, 09:00-12:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-dermatology",
        "facility_external_id": "demo-clinic-community",
        "department": "Dermatology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Tue/Thu, 15:00-18:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-endocrinology",
        "facility_external_id": "demo-hospital-general",
        "department": "Endocrinology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Mon/Thu, 11:00-14:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-pulmonology",
        "facility_external_id": "demo-hospital-general",
        "department": "Pulmonology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Tue/Fri, 10:00-13:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-gastroenterology",
        "facility_external_id": "demo-clinic-community",
        "department": "Gastroenterology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Wed, 14:00-17:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-neurology",
        "facility_external_id": "demo-hospital-general",
        "department": "Neurology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Thu, 10:00-13:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-nephrology",
        "facility_external_id": "demo-hospital-general",
        "department": "Nephrology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Fri, 10:00-13:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-hematology",
        "facility_external_id": "demo-hospital-general",
        "department": "Hematology",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Mon, 14:00-17:00 (demo schedule)",
    },
    {
        "doctor_external_id": "demo-doctor-orthopaedics",
        "facility_external_id": "demo-clinic-community",
        "department": "Orthopaedics",
        "role": "Consultant",
        "is_primary": True,
        "schedule_notes": "Tue/Sat, 10:00-13:00 (demo schedule)",
    },
]


def seed_affiliations(db: Session) -> int:
    """Insert missing provider affiliations; return how many were created."""
    created = 0
    for data in SYNTHETIC_AFFILIATIONS:
        doctor = db.execute(
            select(HealthcareResource).where(
                HealthcareResource.external_id == data["doctor_external_id"]
            )
        ).scalar_one_or_none()
        facility = db.execute(
            select(HealthcareResource).where(
                HealthcareResource.external_id == data["facility_external_id"]
            )
        ).scalar_one_or_none()
        if doctor is None or facility is None:
            continue
        exists = db.execute(
            select(ProviderAffiliation.id).where(
                ProviderAffiliation.doctor_id == doctor.id,
                ProviderAffiliation.facility_id == facility.id,
            )
        ).first()
        if exists:
            continue
        db.add(
            ProviderAffiliation(
                doctor_id=doctor.id,
                facility_id=facility.id,
                department=data["department"],
                role=data["role"],
                is_primary=data["is_primary"],
                schedule_notes=data["schedule_notes"],
            )
        )
        created += 1
    db.commit()
    return created


def seed_resources(db: Session, *, embed: bool = True) -> int:
    """Insert missing demo resources; return how many were created.

    Idempotent: records are matched by ``external_id``.
    """
    source = db.execute(
        select(ResourceSource).where(ResourceSource.name == DEMO_SOURCE_NAME)
    ).scalar_one_or_none()
    if source is None:
        source = ResourceSource(
            name=DEMO_SOURCE_NAME,
            source_type="synthetic",
            license="Demo data - not for clinical use",
            attribution=DEMO_SOURCE_ATTRIBUTION,
            notes="Generated locally; every row is labelled synthetic_demo.",
        )
        db.add(source)
        db.flush()

    embedder = get_embedder() if embed else None
    created = 0
    for data in SYNTHETIC_RESOURCES:
        existing = db.execute(
            select(HealthcareResource).where(
                HealthcareResource.source_id == source.id,
                HealthcareResource.external_id == data["external_id"],
            )
        ).scalar_one_or_none()
        if existing is not None:
            if "booking_url" in data:
                existing.booking_url = data["booking_url"]
            if "accepting_new_patients" in data:
                existing.accepting_new_patients = data["accepting_new_patients"]
            continue
        resource = HealthcareResource(
            source_id=source.id, provenance_status="synthetic_demo", **data
        )
        if embedder is not None:
            resource.embedding = embedder.embed(resource.to_candidate_text())
            resource.embedding_model = embedder.model_name
            resource.embedding_dim = embedder.dimension
        db.add(resource)
        created += 1

    db.commit()
    seed_affiliations(db)
    return created


def seed_demo_data(db: Session, *, embed: bool = True) -> dict[str, int]:
    """Seed resources plus affiliations and return counts for the API."""
    before_affiliations = db.execute(
        select(func.count()).select_from(ProviderAffiliation)
    ).scalar_one()
    created_resources = seed_resources(db, embed=embed)
    total_affiliations = db.execute(
        select(func.count()).select_from(ProviderAffiliation)
    ).scalar_one()
    total_resources = db.execute(
        select(func.count()).select_from(HealthcareResource)
    ).scalar_one()
    return {
        "created_resources": created_resources,
        "created_affiliations": int(total_affiliations - before_affiliations),
        "total_resources": int(total_resources),
        "total_affiliations": int(total_affiliations),
    }


def main() -> None:
    from app.database.init_db import init_db
    from app.database.session import SessionLocal

    init_db()
    db = SessionLocal()
    try:
        counts = seed_demo_data(db)
    finally:
        db.close()
    print(
        "Created {created_resources} demo resources and "
        "{created_affiliations} affiliations. Totals: {total_resources} "
        "resources / {total_affiliations} affiliations.".format(**counts)
    )


if __name__ == "__main__":
    main()

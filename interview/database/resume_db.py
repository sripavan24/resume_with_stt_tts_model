from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from django.db import transaction

from interview.models import Resume

from interview.utils.logger import setup_logger

logger = setup_logger("resume_db")


def create_resume(
    file_name: str,
    file_path: str,
    raw_text: str = "",
    parsed_json: Optional[dict[str, Any]] = None,
    candidate_profile: Optional[dict[str, Any]] = None,
    jd_file_name: str = "",
    jd_file_path: str = "",
    jd_raw_text: str = "",
    jd_parsed_json: Optional[dict[str, Any]] = None,
) -> Resume:
    resume = Resume.objects.create(
        file_name=file_name,
        file_path=file_path,
        raw_text=raw_text,
        parsed_json=parsed_json or {},
        candidate_profile=candidate_profile or {},
        jd_file_name=jd_file_name,
        jd_file_path=jd_file_path,
        jd_raw_text=jd_raw_text,
        jd_parsed_json=jd_parsed_json or {},
    )
    logger.info(
        "Created resume %s (jd_attached=%s)",
        resume.id,
        bool(jd_raw_text),
    )
    return resume


def get_resume(resume_id: UUID) -> Optional[Resume]:
    try:
        return Resume.objects.get(id=resume_id)
    except Resume.DoesNotExist:
        logger.warning("Resume %s not found", resume_id)
        return None


def update_parsed_data(
    resume_id: UUID,
    raw_text: str,
    parsed_json: dict[str, Any],
) -> Optional[Resume]:
    resume = get_resume(resume_id)
    if resume is None:
        return None
    resume.raw_text = raw_text
    resume.parsed_json = parsed_json
    resume.save(update_fields=["raw_text", "parsed_json"])
    logger.info("Updated parsed data for resume %s", resume_id)
    return resume


def update_jd_data(
    resume_id: UUID,
    jd_file_name: str,
    jd_file_path: str,
    jd_raw_text: str,
    jd_parsed_json: dict[str, Any],
) -> Optional[Resume]:
    resume = get_resume(resume_id)
    if resume is None:
        return None
    resume.jd_file_name = jd_file_name
    resume.jd_file_path = jd_file_path
    resume.jd_raw_text = jd_raw_text
    resume.jd_parsed_json = jd_parsed_json
    resume.save(
        update_fields=[
            "jd_file_name",
            "jd_file_path",
            "jd_raw_text",
            "jd_parsed_json",
        ]
    )
    logger.info("Updated JD data for resume %s", resume_id)
    return resume


def update_candidate_profile(
    resume_id: UUID,
    profile: dict[str, Any],
) -> Optional[Resume]:
    resume = get_resume(resume_id)
    if resume is None:
        return None
    resume.candidate_profile = profile
    resume.save(update_fields=["candidate_profile"])
    logger.info("Updated candidate profile for resume %s", resume_id)
    return resume


def save_embedding(resume_id: UUID, embedding_bytes: bytes) -> None:
    Resume.objects.filter(id=resume_id).update(embedding=embedding_bytes)
    logger.info("Saved embedding for resume %s", resume_id)


def list_resumes() -> list[Resume]:
    return list(Resume.objects.all())
from __future__ import annotations

import re
from typing import Any, Optional


def extract_emails(text: str) -> list[str]:
    pattern = r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    return list(set(re.findall(pattern, text)))


def extract_phones(text: str) -> list[str]:
    pattern = r"[\+]?[\d\s\-\(\)]{7,20}"
    return list(set(re.findall(pattern, text)))


def extract_name(text: str) -> str:
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines:
        first_line = lines[0]
        if len(first_line.split()) <= 5 and not any(
            kw in first_line.lower()
            for kw in ["resume", "cv", "curriculum", "vitae", "email", "phone"]
        ):
            return first_line
    return ""


def extract_section(text: str, section_keywords: list[str]) -> str:
    lines = text.split("\n")
    capture = False
    section_lines: list[str] = []
    end_keywords = [
        "education",
        "experience",
        "skills",
        "projects",
        "certifications",
        "publications",
        "languages",
        "interests",
        "references",
    ]

    for line in lines:
        stripped = line.strip().lower()
        if any(kw in stripped for kw in section_keywords):
            capture = True
            continue
        if capture:
            if any(
                kw in stripped and kw not in [k.lower() for k in section_keywords]
                for kw in end_keywords
            ):
                break
            section_lines.append(line)

    return "\n".join(section_lines).strip()


def extract_skills(text: str) -> list[str]:
    section = extract_section(text, ["skills", "technical skills", "core competencies"])
    if not section:
        return []
    tokens = re.split(r"[,•\-\|\n]+", section)
    return [t.strip() for t in tokens if t.strip() and len(t.strip()) > 1]


def extract_education(text: str) -> list[dict[str, str]]:
    section = extract_section(text, ["education", "academic"])
    if not section:
        return []
    entries: list[dict[str, str]] = []
    blocks = re.split(r"\n\s*\n", section)
    for block in blocks:
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if lines:
            entries.append(
                {
                    "institution": lines[0] if len(lines) > 0 else "",
                    "detail": " | ".join(lines[1:]) if len(lines) > 1 else "",
                }
            )
    return entries


def extract_experience(text: str) -> list[dict[str, str]]:
    section = extract_section(
        text, ["experience", "work experience", "employment", "professional"]
    )
    if not section:
        return []
    entries: list[dict[str, str]] = []
    blocks = re.split(r"\n\s*\n", section)
    for block in blocks:
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if lines:
            entries.append(
                {
                    "title_company": lines[0] if len(lines) > 0 else "",
                    "description": "\n".join(lines[1:]) if len(lines) > 1 else "",
                }
            )
    return entries


def extract_projects(text: str) -> list[dict[str, str]]:
    section = extract_section(text, ["projects", "project"])
    if not section:
        return []
    entries: list[dict[str, str]] = []
    blocks = re.split(r"\n\s*\n", section)
    for block in blocks:
        lines = [l.strip() for l in block.split("\n") if l.strip()]
        if lines:
            entries.append(
                {
                    "name": lines[0] if len(lines) > 0 else "",
                    "description": "\n".join(lines[1:]) if len(lines) > 1 else "",
                }
            )
    return entries


def extract_certifications(text: str) -> list[str]:
    section = extract_section(text, ["certifications", "certificates", "licenses"])
    if not section:
        return []
    return [line.strip() for line in section.split("\n") if line.strip()]


def extract_structured_data(text: str) -> dict[str, Any]:
    return {
        "name": extract_name(text),
        "email": extract_emails(text),
        "phone": extract_phones(text),
        "skills": extract_skills(text),
        "education": extract_education(text),
        "experience": extract_experience(text),
        "projects": extract_projects(text),
        "certifications": extract_certifications(text),
        "raw_preview": text[:500],
    }


# ----------------------------------------------------------------------
# Job Description extraction
# ----------------------------------------------------------------------

def extract_job_title(text: str) -> str:
    lines = [line.strip() for line in text.split("\n") if line.strip()]
    if lines:
        first_line = lines[0]
        if len(first_line.split()) <= 8:
            return first_line
    return ""


def extract_requirements(text: str) -> list[str]:
    section = extract_section(
        text,
        [
            "requirements",
            "required skills",
            "required qualifications",
            "what you'll need",
            "what we're looking for",
            "minimum qualifications",
        ],
    )
    if not section:
        return []
    tokens = re.split(r"[•\-\n]+", section)
    return [t.strip() for t in tokens if t.strip() and len(t.strip()) > 2]


def extract_responsibilities(text: str) -> list[str]:
    section = extract_section(
        text,
        [
            "responsibilities",
            "what you'll do",
            "role overview",
            "key responsibilities",
            "duties",
        ],
    )
    if not section:
        return []
    tokens = re.split(r"[•\-\n]+", section)
    return [t.strip() for t in tokens if t.strip() and len(t.strip()) > 2]


def extract_preferred_qualifications(text: str) -> list[str]:
    section = extract_section(
        text,
        [
            "preferred qualifications",
            "nice to have",
            "bonus points",
            "preferred skills",
        ],
    )
    if not section:
        return []
    tokens = re.split(r"[•\-\n]+", section)
    return [t.strip() for t in tokens if t.strip() and len(t.strip()) > 2]


def extract_jd_skills(text: str) -> list[str]:
    # Job descriptions often list required tech/tools inline rather than under
    # a clean "skills" header, so fall back to combining requirements +
    # preferred quals if a dedicated skills section isn't found.
    section = extract_section(text, ["skills", "tech stack", "technologies"])
    if section:
        tokens = re.split(r"[,•\-\|\n]+", section)
        skills = [t.strip() for t in tokens if t.strip() and len(t.strip()) > 1]
        if skills:
            return skills
    return []


def extract_jd_data(text: str) -> dict[str, Any]:
    """
    Structured extraction for a Job Description PDF, mirroring
    extract_structured_data() for resumes so both can be merged into
    a single context object for question generation.
    """
    return {
        "job_title": extract_job_title(text),
        "requirements": extract_requirements(text),
        "responsibilities": extract_responsibilities(text),
        "preferred_qualifications": extract_preferred_qualifications(text),
        "skills": extract_jd_skills(text),
        "raw_preview": text[:500],
    }
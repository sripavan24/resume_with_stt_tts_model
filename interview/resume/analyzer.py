from __future__ import annotations

import json
from typing import Any, Optional

from interview.llm.prompts import RESUME_ANALYSIS_PROMPT
from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("resume_analyzer")


def analyze_resume(
    parsed_data: dict[str, Any],
    client: Any,
) -> dict[str, Any]:
    prompt = RESUME_ANALYSIS_PROMPT.format(
        parsed_json=json.dumps(parsed_data, indent=2)
    )

    try:
        response = client.chat.completions.create(
            model=settings.openai_model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert HR analyst and technical recruiter.",
                },
                {"role": "user", "content": prompt},
            ],
            response_format={"type": "json_object"},
            temperature=0.3,
        )
        content = response.choices[0].message.content
        if not content:
            raise ValueError("Empty LLM response")

        profile = json.loads(content)
        logger.info("Resume analysis complete — profile generated")
        return profile

    except Exception as exc:
        logger.error("Resume analysis failed: %s", exc)
        return _fallback_profile(parsed_data)


def _fallback_profile(parsed_data: dict[str, Any]) -> dict[str, Any]:
    skills = parsed_data.get("skills", [])
    return {
        "summary": "Candidate profile (fallback — LLM unavailable)",
        "strengths": skills[:5] if skills else ["Not identified"],
        "weak_areas": [],
        "suggested_focus": skills[:3] if skills else [],
        "years_experience_estimate": None,
        "top_skills": skills[:5] if skills else [],
        "skill_gaps": [],
        "recommended_role": "",
    }

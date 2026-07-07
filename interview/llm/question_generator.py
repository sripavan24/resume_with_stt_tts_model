from __future__ import annotations

import json
from typing import Any, Optional

from interview.llm.prompts import QUESTION_GENERATION_PROMPT
from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("question_generator")


class QuestionGenerator:
    def __init__(self, client: Any) -> None:
        self.client = client

    def generate(
        self,
        profile: dict[str, Any],
        resume_json: dict[str, Any],
        embedding_context: str,
        conversation_history: list[dict[str, str]],
        question_index: int,
        previous_evaluations: list[dict[str, Any]],
    ) -> dict[str, Any]:
        history_str = json.dumps(conversation_history, indent=2) if conversation_history else "[]"
        eval_str = json.dumps(previous_evaluations, indent=2) if previous_evaluations else "[]"

        prompt = QUESTION_GENERATION_PROMPT.format(
            profile=json.dumps(profile, indent=2),
            resume_json=json.dumps(resume_json, indent=2),
            embedding_context=embedding_context or "No additional context.",
            conversation_history=history_str,
            question_index=question_index,
            previous_evaluations=eval_str,
        )

        try:
            response = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert technical interviewer. Generate JSON only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.7,
            )
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty LLM response")

            result = json.loads(content)
            logger.info("Generated question %d: %s", question_index, result.get("question", "")[:60])
            return result

        except Exception as exc:
            logger.error("Question generation failed: %s", exc)
            return self._fallback_question(question_index)

    def _fallback_question(self, question_index: int) -> dict[str, Any]:
        fallbacks = [
            {
                "question": "Tell me about yourself and your background.",
                "type": "behavioral",
                "difficulty": "beginner",
                "expected_keywords": ["experience", "skills", "background"],
            },
            {
                "question": "What is your most significant technical achievement?",
                "type": "project",
                "difficulty": "intermediate",
                "expected_keywords": ["project", "technology", "result"],
            },
            {
                "question": "Describe a challenging problem you solved.",
                "type": "experience",
                "difficulty": "intermediate",
                "expected_keywords": ["problem", "solution", "outcome"],
            },
        ]
        idx = min(question_index, len(fallbacks) - 1)
        return fallbacks[idx]

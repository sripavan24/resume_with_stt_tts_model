from __future__ import annotations

import json
from typing import Any, Optional

from interview.llm.prompts import EVALUATION_PROMPT
from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("evaluator")


class AnswerEvaluator:
    def __init__(self, client: Any) -> None:
        self.client = client

    def evaluate(
        self,
        question: str,
        question_type: str,
        difficulty: str,
        answer: str,
        profile: dict[str, Any],
        resume_context: str = "",
    ) -> dict[str, Any]:
        if not answer or not answer.strip():
            return self._empty_answer_evaluation()

        prompt = EVALUATION_PROMPT.format(
            question=question,
            question_type=question_type,
            difficulty=difficulty,
            answer=answer,
            profile=json.dumps(profile, indent=2),
            resume_context=resume_context or "No additional context.",
        )

        try:
            response = self.client.chat.completions.create(
                model=settings.openai_model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert interview evaluator. Return JSON only.",
                    },
                    {"role": "user", "content": prompt},
                ],
                response_format={"type": "json_object"},
                temperature=0.3,
            )
            content = response.choices[0].message.content
            if not content:
                raise ValueError("Empty LLM response")

            result = json.loads(content)
            logger.info(
                "Evaluation complete — overall: %.1f", result.get("overall_score", 0)
            )
            return result

        except Exception as exc:
            logger.error("Evaluation failed: %s", exc)
            return self._fallback_evaluation()

    def _empty_answer_evaluation(self) -> dict[str, Any]:
        return {
            "technical_score": 0.0,
            "communication_score": 0.0,
            "confidence_score": 0.0,
            "completeness_score": 0.0,
            "relevance_score": 0.0,
            "overall_score": 0.0,
            "feedback": "No answer provided.",
            "suggestions": "Please provide a response.",
            "follow_up_question": None,
        }

    def _fallback_evaluation(self) -> dict[str, Any]:
        return {
            "technical_score": 5.0,
            "communication_score": 5.0,
            "confidence_score": 5.0,
            "completeness_score": 5.0,
            "relevance_score": 5.0,
            "overall_score": 5.0,
            "feedback": "Evaluation could not be completed. Average score assigned.",
            "suggestions": "Review the topic and provide more detail in future answers.",
            "follow_up_question": None,
        }

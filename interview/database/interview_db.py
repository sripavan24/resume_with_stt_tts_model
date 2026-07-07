from __future__ import annotations

from typing import Any, Optional
from uuid import UUID

from django.utils import timezone

from interview.models import (
    Answer,
    DifficultyLevel,
    Evaluation,
    InterviewSession,
    Question,
    QuestionType,
    Transcript,
)
from channels.db import database_sync_to_async
from interview.utils.logger import setup_logger

logger = setup_logger("interview_db")

def create_session(resume_id: UUID) -> InterviewSession:
    from interview.models import Resume

    resume = Resume.objects.get(id=resume_id)
    session = InterviewSession.objects.create(resume=resume)
    logger.info("Created session %s for resume %s", session.id, resume_id)
    return session


def get_session(session_id: UUID) -> Optional[InterviewSession]:
    try:
        return InterviewSession.objects.get(id=session_id)
    except InterviewSession.DoesNotExist:
        logger.warning("Session %s not found", session_id)
        return None

@database_sync_to_async
def end_session(session_id: UUID) -> Optional[InterviewSession]:
    try:
        session = InterviewSession.objects.get(id=session_id)
    except InterviewSession.DoesNotExist:
        logger.warning("Session %s not found", session_id)
        return None

    session.ended_at = timezone.now()
    session.is_completed = True
    session.save(update_fields=["ended_at", "is_completed"])
    logger.info("Ended session %s", session_id)
    return session

@database_sync_to_async
def save_question(
    session_id: UUID,
    text: str,
    qtype: str = QuestionType.TECHNICAL.value,
    difficulty: str = DifficultyLevel.INTERMEDIATE.value,
    order: int = 0,
) -> Question:
    session = InterviewSession.objects.get(id=session_id)
    if session is None:
        raise ValueError(f"Session {session_id} not found")
    question = Question.objects.create(
        session=session,
        text=text,
        question_type=qtype,
        difficulty=difficulty,
        order=order,
    )
    logger.info("Saved question %d for session %s", order, session_id)
    return question


def get_questions(session_id: UUID) -> list[Question]:
    return list(
        Question.objects.filter(session_id=session_id).order_by("order")
    )

@database_sync_to_async
def create_answer(
    session_id: UUID,
    question_id: UUID,
    transcript: str = "",
    audio_path: str = "",
) -> Answer:
    session = InterviewSession.objects.get(id=session_id)
    question = Question.objects.get(id=question_id)
    answer = Answer.objects.create(
        session=session,
        question=question,
        transcript=transcript,
        audio_path=audio_path,
    )
    logger.info("Created answer %s for question %s", answer.id, question_id)
    return answer

@database_sync_to_async
def update_answer_transcript(answer_id: UUID, transcript: str) -> Optional[Answer]:
    try:
        answer = Answer.objects.get(id=answer_id)
        answer.transcript = transcript
        answer.ended_at = timezone.now()
        answer.save(update_fields=["transcript", "ended_at"])
        return answer
    except Answer.DoesNotExist:
        logger.warning("Answer %s not found", answer_id)
        return None

@database_sync_to_async
def save_evaluation(
    session_id: UUID,
    question_id: UUID,
    answer_id: UUID,
    scores: dict[str, float],
    suggestions: str = "",
    feedback: str = "",
) -> Evaluation:
    session = InterviewSession.objects.get(id=session_id)
    evaluation = Evaluation.objects.create(
        session=session,
        question_id=question_id,
        answer_id=answer_id,
        technical_score=scores.get("technical", 0.0),
        communication_score=scores.get("communication", 0.0),
        confidence_score=scores.get("confidence", 0.0),
        completeness_score=scores.get("completeness", 0.0),
        relevance_score=scores.get("relevance", 0.0),
        overall_score=scores.get("overall", 0.0),
        suggestions=suggestions,
        feedback=feedback,
    )
    logger.info("Saved evaluation %s", evaluation.id)
    return evaluation


@database_sync_to_async
def save_transcript(
    session_id: UUID,
    text: str,
    is_final: bool = False,
) -> Transcript:
    session = InterviewSession.objects.get(id=session_id)

    return Transcript.objects.create(
        session=session,
        text=text,
        is_final=is_final,
    )

@database_sync_to_async
def save_final_report(
    session_id: UUID,
    report: dict[str, Any],
) -> Optional[InterviewSession]:
    try:
        session = InterviewSession.objects.get(id=session_id)
    except InterviewSession.DoesNotExist:
        logger.warning("Session %s not found", session_id)
        return None

    session.final_report = report
    session.overall_score = report.get("overall_score", 0.0)
    session.skill_scores = report.get("skill_scores", {})
    session.save(update_fields=["final_report", "overall_score", "skill_scores"])

    logger.info("Saved final report for session %s", session_id)
    return session
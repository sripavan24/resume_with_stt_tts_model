from __future__ import annotations

import base64
import json
import uuid
from typing import Any, Optional
from uuid import UUID

from asgiref.sync import sync_to_async
from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncWebsocketConsumer
from openai import OpenAI

from interview.database.interview_db import (
    create_answer,
    create_session,
    end_session,
    get_session,
    save_evaluation,
    save_final_report,
    save_question,
    save_transcript,
)
from interview.database.resume_db import get_resume
from interview.llm.evaluator import AnswerEvaluator
from interview.llm.feedback import generate_final_report
from interview.llm.question_generator import QuestionGenerator
from interview.speech.audio_processor import AudioProcessor
from interview.speech.stt import stt_service
from interview.speech.tts import tts_service
from interview.speech.websocket_audio import AudioStreamHandler
from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("consumers")


class InterviewConsumer(AsyncWebsocketConsumer):
    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.session_id: Optional[UUID] = None
        self.session: Optional[Any] = None
        self.resume: Optional[Any] = None
        self.resume_data: dict[str, Any] = {}
        self.candidate_profile: dict[str, Any] = {}
        self.jd_data: dict[str, Any] = {}

        self.question_index: int = 0
        self.current_question_id: Optional[UUID] = None
        self.current_answer: Optional[Any] = None
        self.conversation_history: list[dict[str, str]] = []
        self.evaluations: list[dict[str, Any]] = []
        self.questions_asked: list[dict[str, Any]] = []

        self._audio_processor: AudioProcessor = AudioProcessor()
        self._llm_client: Optional[OpenAI] = None
        self._question_generator: Optional[QuestionGenerator] = None
        self._evaluator: Optional[AnswerEvaluator] = None
        self._audio_handler: Optional[AudioStreamHandler] = None

    @property
    def llm_client(self) -> OpenAI:
        if self._llm_client is None:
            self._llm_client = OpenAI(api_key=settings.openai_api_key)
        return self._llm_client

    @property
    def question_generator(self) -> QuestionGenerator:
        if self._question_generator is None:
            self._question_generator = QuestionGenerator(self.llm_client)
        return self._question_generator

    @property
    def evaluator(self) -> AnswerEvaluator:
        if self._evaluator is None:
            self._evaluator = AnswerEvaluator(self.llm_client)
        return self._evaluator

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------

    async def connect(self) -> None:
        raw_session_id = self.scope["url_route"]["kwargs"].get("session_id")

        if isinstance(raw_session_id, UUID):
            self.session_id = raw_session_id
        else:
            try:
                self.session_id = UUID(str(raw_session_id))
            except (ValueError, TypeError):
                logger.warning("Invalid session_id: %s", raw_session_id)
                await self.close(code=4000)
                return

        self.session = await database_sync_to_async(get_session)(self.session_id)
        if self.session is None:
            logger.warning("Session %s not found", self.session_id)
            await self.close(code=4004)
            return

        self.resume = await database_sync_to_async(get_resume)(self.session.resume_id)
        if self.resume is None:
            logger.warning("Resume not found for session %s", self.session_id)
            await self.close(code=4004)
            return

        self.resume_data = self.resume.parsed_json or {}
        self.candidate_profile = self.resume.candidate_profile or {}
        self.jd_data = self.resume.jd_parsed_json or {}

        self._audio_handler = AudioStreamHandler(
            consumer=self,
            audio_processor=self._audio_processor,
            on_transcript_ready=self._on_transcript_ready,
        )

        await self.accept()
        logger.info("WebSocket connected: session %s", self.session_id)
        await self._send_first_question()

    async def disconnect(self, code: int) -> None:
        logger.info(
            "WebSocket disconnected (code=%s): session %s", code, self.session_id
        )
        if self.session_id and self.question_index > 0:
            await self._generate_and_save_report()

    async def receive(
        self, text_data: Optional[str] = None, bytes_data: Optional[bytes] = None
    ) -> None:
        if text_data and self._audio_handler:
            await self._audio_handler.handle_text_message(text_data)
        elif bytes_data and self._audio_handler:
            await self._audio_handler.handle_audio_chunk(bytes_data)

    # ------------------------------------------------------------------
    # Transcription
    # ------------------------------------------------------------------

    async def _on_transcript_ready(self, audio_bytes: bytes) -> None:
        wav_bytes = self._audio_processor.pcm_to_wav(audio_bytes)
        transcript = await self._transcribe_audio(audio_bytes)

        if not transcript:
            logger.debug("Empty transcription, skipping")
            return

        logger.info("Transcript: %s", transcript[:80])
        await save_transcript(self.session_id, transcript, is_final=False)

        await self.send_json({
            "type": "transcript",
            "text": transcript,
            "is_final": False,
        })

        await self._evaluate_answer(transcript)

    async def _transcribe_audio(self, audio_bytes: bytes) -> str:
        try:
            text = await sync_to_async(stt_service.transcribe)(audio_bytes)
            return text
        except Exception as exc:
            logger.error("STT failed: %s", exc)
            return ""

    # ------------------------------------------------------------------
    # Question flow
    # ------------------------------------------------------------------

    async def _send_first_question(self) -> None:
        result = await self._generate_question()
        question_text = result.get("question", "Tell me about yourself.")
        qtype = result.get("type", "behavioral")
        difficulty = result.get("difficulty", "intermediate")

        question_obj = await database_sync_to_async(save_question)(
            self.session_id,
            question_text,
            qtype=qtype,
            difficulty=difficulty,
            order=self.question_index,
        )
        self.current_question_id = question_obj.id
        self.questions_asked.append({
            "question": question_text,
            "type": qtype,
            "difficulty": difficulty,
        })

        await self._speak_question(question_text)

    async def _generate_question(self) -> dict[str, Any]:
        embedding_context = ""
        # Merge the job description into the resume context so the LLM
        # tailors questions to this specific role, without needing to
        # change QuestionGenerator's signature or the prompt template.
        resume_json_with_jd = {
            **self.resume_data,
            "job_description": self.jd_data,
        }
        result = await sync_to_async(self.question_generator.generate)(
            profile=self.candidate_profile,
            resume_json=resume_json_with_jd,
            embedding_context=embedding_context,
            conversation_history=self.conversation_history,
            question_index=self.question_index,
            previous_evaluations=self.evaluations,
        )
        return result

    async def _speak_question(self, question_text: str) -> None:
        try:
            pcm_bytes = await sync_to_async(tts_service.synthesize)(question_text)
            encoded = base64.b64encode(pcm_bytes).decode("utf-8")

            await self.send_json({
                "type": "question",
                "question": question_text,
                "audio": encoded,
                "question_index": self.question_index,
                "sample_rate": settings.audio_sample_rate,
            })

            self.conversation_history.append({"role": "ai", "content": question_text})
            logger.info("Sent question %d: %s", self.question_index, question_text[:60])

            answer_obj = await database_sync_to_async(create_answer)(
                self.session_id,
                self.current_question_id,
            )
            self.current_answer = answer_obj

        except Exception as exc:
            logger.error("TTS/Question send failed: %s", exc)
            await self.send_json({
                "type": "question",
                "question": question_text,
                "audio": None,
                "question_index": self.question_index,
            })

    async def _evaluate_answer(self, transcript: str) -> None:
        if not self.current_question_id or not self.current_answer:
            logger.warning("No current question/answer to evaluate")
            return

        q_data = self.questions_asked[-1] if self.questions_asked else {}
        resume_context = json.dumps(self.resume_data)[:2000]

        evaluation = await sync_to_async(self.evaluator.evaluate)(
            question=q_data.get("question", ""),
            question_type=q_data.get("type", "technical"),
            difficulty=q_data.get("difficulty", "intermediate"),
            answer=transcript,
            profile=self.candidate_profile,
            resume_context=resume_context,
        )

        self.evaluations.append(evaluation)

        scores = {
            "technical": evaluation.get("technical_score", 0),
            "communication": evaluation.get("communication_score", 0),
            "confidence": evaluation.get("confidence_score", 0),
            "completeness": evaluation.get("completeness_score", 0),
            "relevance": evaluation.get("relevance_score", 0),
            "overall": evaluation.get("overall_score", 0),
        }

        await database_sync_to_async(save_evaluation)(
            session_id=self.session_id,
            question_id=self.current_question_id,
            answer_id=self.current_answer.id,
            scores=scores,
            suggestions=evaluation.get("suggestions", ""),
            feedback=evaluation.get("feedback", ""),
        )

        self.conversation_history.append({"role": "candidate", "content": transcript})

        await self.send_json({
            "type": "evaluation",
            "scores": scores,
            "feedback": evaluation.get("feedback", ""),
            "suggestions": evaluation.get("suggestions", ""),
        })

        self.question_index += 1

        if self.question_index >= 6:
            await self._end_interview()
        else:
            follow_up = evaluation.get("follow_up_question")
            if follow_up:
                await self._speak_question(follow_up)
            else:
                await self._send_next_question()

    async def _send_next_question(self) -> None:
        await self.send_json({"type": "ready_for_next", "message": "Listening for next question..."})

        result = await self._generate_question()
        question_text = result.get(
            "question",
            "Shall I move to the next question?",
        )
        qtype = result.get("type", "follow_up")
        difficulty = result.get("difficulty", "intermediate")

        question_obj = await database_sync_to_async(save_question)(
            self.session_id,
            question_text,
            qtype=qtype,
            difficulty=difficulty,
            order=self.question_index,
        )
        self.current_question_id = question_obj.id
        self.questions_asked.append({
            "question": question_text,
            "type": qtype,
            "difficulty": difficulty,
        })

        await self._speak_question(question_text)

    # ------------------------------------------------------------------
    # Wrap-up
    # ------------------------------------------------------------------

    async def _end_interview(self) -> None:
        await self.send_json({
            "type": "interview_ending",
            "message": "The interview is complete. Generating your final report...",
        })

        await self._generate_and_save_report()

    async def _generate_and_save_report(self) -> None:
        if not self.session_id:
            return

        qa_pairs = [
            {"question": q.get("question", ""), "answer": c.get("content", "")}
            for q, c in zip(
                self.questions_asked,
                [h for h in self.conversation_history if h["role"] == "candidate"],
            )
        ]

        report = await sync_to_async(generate_final_report)(
            profile=self.candidate_profile,
            questions_and_answers=qa_pairs,
            evaluations=self.evaluations,
            client=self.llm_client,
        )

        await database_sync_to_async(save_final_report)(self.session_id, report)
        await database_sync_to_async(end_session)(self.session_id)

        await self.send_json({
            "type": "final_report",
            "report": report,
            "redirect_url": f"/dashboard/{self.session_id}/",
        })

        logger.info("Interview completed for session %s", self.session_id)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    async def send_json(self, data: dict[str, Any]) -> None:
        try:
            await super().send(text_data=json.dumps(data))
        except Exception as exc:
            logger.error("send_json failed: %s", exc)
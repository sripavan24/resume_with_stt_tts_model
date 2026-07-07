from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import Any
from interview.database.interview_db import get_session
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from openai import OpenAI

from interview.database.interview_db import create_session
from interview.database.resume_db import (
    create_resume,
    get_resume,
    update_candidate_profile,
    update_parsed_data,
    update_jd_data,
    list_resumes,
)
from interview.resume.analyzer import analyze_resume
from interview.resume.extractor import extract_structured_data, extract_jd_data
from interview.resume.parser import parse_resume, parse_pdf
from interview.utils.config import settings
from interview.utils.logger import setup_logger

logger = setup_logger("views")


def upload_view(request: HttpRequest) -> HttpResponse:
    if request.method == "POST":
        pdf_file = request.FILES.get("resume")
        jd_file = request.FILES.get("job_description")

        if not pdf_file:
            return render(
                request, "upload.html", {"error": "No resume file selected"}
            )

        if not jd_file:
            return render(
                request, "upload.html", {"error": "No job description file selected"}
            )

        if not pdf_file.name.lower().endswith(".pdf"):
            return render(
                request, "upload.html", {"error": "Resume must be a PDF file"}
            )

        if not jd_file.name.lower().endswith(".pdf"):
            return render(
                request,
                "upload.html",
                {"error": "Job description must be a PDF file"},
            )

        upload_path = settings.upload_dir / pdf_file.name
        with open(upload_path, "wb") as f:
            for chunk in pdf_file.chunks():
                f.write(chunk)
        logger.info("Saved uploaded resume PDF: %s", upload_path)

        jd_upload_path = settings.upload_dir / jd_file.name
        with open(jd_upload_path, "wb") as f:
            for chunk in jd_file.chunks():
                f.write(chunk)
        logger.info("Saved uploaded JD PDF: %s", jd_upload_path)

        try:
            raw_text = parse_resume(upload_path)
            if not raw_text:
                return render(
                    request,
                    "upload.html",
                    {"error": "Could not extract text from resume PDF"},
                )

            jd_raw_text = parse_pdf(jd_upload_path)
            if not jd_raw_text:
                return render(
                    request,
                    "upload.html",
                    {"error": "Could not extract text from job description PDF"},
                )

            parsed_data = extract_structured_data(raw_text)
            jd_parsed_data = extract_jd_data(jd_raw_text)

            resume_obj = create_resume(
                file_name=pdf_file.name,
                file_path=str(upload_path),
                raw_text=raw_text,
                parsed_json=parsed_data,
                jd_file_name=jd_file.name,
                jd_file_path=str(jd_upload_path),
                jd_raw_text=jd_raw_text,
                jd_parsed_json=jd_parsed_data,
            )

            try:
                client = OpenAI(api_key=settings.openai_api_key)
                profile = analyze_resume(parsed_data, client)
                update_candidate_profile(resume_obj.id, profile)
            except Exception as exc:
                logger.warning("LLM analysis skipped: %s", exc)
                profile = {}
                update_candidate_profile(resume_obj.id, profile)

            return redirect("start_interview", resume_id=resume_obj.id)

        except Exception as exc:
            logger.error("Resume/JD processing failed: %s", exc)
            return render(
                request,
                "upload.html",
                {"error": f"Processing failed: {exc}"},
            )

    return render(request, "upload.html")


def start_interview_view(
    request: HttpRequest, resume_id: uuid.UUID
) -> HttpResponse:
    resume = get_resume(resume_id)
    if resume is None:
        return render(
            request, "upload.html", {"error": "Resume not found"}
        )

    session = create_session(resume_id)
    logger.info("Created interview session %s for resume %s", session.id, resume_id)

    return redirect("interview", session_id=session.id)


def interview_view(
    request: HttpRequest, session_id: uuid.UUID
) -> HttpResponse:

    session = get_session(session_id)

    if session is None:
        return render(
            request,
            "upload.html",
            {"error": "Interview session not found"},
        )

    resume = get_resume(session.resume_id)

    context = {
        "session_id": str(session_id),
        "resume_name": resume.file_name if resume else "Unknown",
        "jd_name": resume.jd_file_name if resume else "Unknown",
        "ws_url": f"ws://{request.get_host()}/ws/interview/{session_id}/",
    }

    return render(request, "interview.html", context)


def dashboard_view(
    request: HttpRequest, session_id: uuid.UUID
) -> HttpResponse:
    from interview.database.interview_db import get_session, get_questions
    from interview.models import Evaluation

    session = get_session(session_id)
    if session is None:
        return render(
            request, "upload.html", {"error": "Session not found"}
        )

    questions = get_questions(session_id)
    evaluations = Evaluation.objects.filter(session_id=session_id).order_by(
        "question__order"
    )

    qa_data: list[dict[str, Any]] = []
    for q in questions:
        evals = evaluations.filter(question_id=q.id)
        eval_data = evals.first()
        qa_data.append(
            {
                "question": q.text,
                "type": q.question_type,
                "difficulty": q.difficulty,
                "scores": {
                    "technical": eval_data.technical_score if eval_data else 0,
                    "communication": eval_data.communication_score if eval_data else 0,
                    "confidence": eval_data.confidence_score if eval_data else 0,
                    "completeness": eval_data.completeness_score if eval_data else 0,
                    "relevance": eval_data.relevance_score if eval_data else 0,
                    "overall": eval_data.overall_score if eval_data else 0,
                }
                if eval_data
                else None,
                "feedback": eval_data.feedback if eval_data else "",
            }
        )

    context: dict[str, Any] = {
        "session_id": str(session_id),
        "resume_name": session.resume.file_name,
        "overall_score": session.overall_score or 0,
        "skill_scores": json.dumps(session.skill_scores or {}),
        "report": json.dumps(session.final_report or {}),
        "qa_data": qa_data,
        "is_completed": session.is_completed,
    }
    return render(request, "dashboard.html", context)
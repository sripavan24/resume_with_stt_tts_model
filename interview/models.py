from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from django.db import models


class DifficultyLevel(str, Enum):
    BEGINNER = "beginner"
    INTERMEDIATE = "intermediate"
    ADVANCED = "advanced"
    EXPERT = "expert"


class QuestionType(str, Enum):
    TECHNICAL = "technical"
    BEHAVIORAL = "behavioral"
    PROJECT = "project"
    EXPERIENCE = "experience"
    SKILL = "skill"
    FOLLOW_UP = "follow_up"


class Resume(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    file_name = models.CharField(max_length=255)
    file_path = models.CharField(max_length=512)
    uploaded_at = models.DateTimeField(auto_now_add=True)

    raw_text = models.TextField(blank=True, default="")

    parsed_json = models.JSONField(null=True, blank=True, default=dict)
    candidate_profile = models.JSONField(null=True, blank=True, default=dict)
    embedding = models.BinaryField(null=True, blank=True)

    # ---- Job Description (uploaded alongside the resume) ----
    jd_file_name = models.CharField(max_length=255, blank=True, default="")
    jd_file_path = models.CharField(max_length=512, blank=True, default="")
    jd_raw_text = models.TextField(blank=True, default="")
    jd_parsed_json = models.JSONField(null=True, blank=True, default=dict)

    class Meta:
        db_table = "resumes"
        ordering = ["-uploaded_at"]

    def __str__(self) -> str:
        return f"Resume({self.file_name})"


class InterviewSession(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    resume = models.ForeignKey(
        Resume, on_delete=models.CASCADE, related_name="sessions"
    )
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    is_completed = models.BooleanField(default=False)

    overall_score = models.FloatField(null=True, blank=True)
    skill_scores = models.JSONField(null=True, blank=True, default=dict)
    final_report = models.JSONField(null=True, blank=True, default=dict)

    class Meta:
        db_table = "interview_sessions"
        ordering = ["-started_at"]

    def __str__(self) -> str:
        return f"InterviewSession({self.id})"


class Question(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        InterviewSession, on_delete=models.CASCADE, related_name="questions"
    )
    text = models.TextField()
    question_type = models.CharField(
        max_length=20,
        choices=[(t.value, t.value) for t in QuestionType],
        default=QuestionType.TECHNICAL.value,
    )
    difficulty = models.CharField(
        max_length=20,
        choices=[(d.value, d.value) for d in DifficultyLevel],
        default=DifficultyLevel.INTERMEDIATE.value,
    )
    order = models.IntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "questions"
        ordering = ["session", "order"]

    def __str__(self) -> str:
        return f"Q{self.order}: {self.text[:60]}..."


class Answer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        InterviewSession, on_delete=models.CASCADE, related_name="answers"
    )
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="answers"
    )
    transcript = models.TextField(blank=True, default="")
    audio_path = models.CharField(max_length=512, blank=True, default="")
    started_at = models.DateTimeField(auto_now_add=True)
    ended_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = "answers"
        ordering = ["started_at"]

    def __str__(self) -> str:
        return f"Answer({self.id})"


class Evaluation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        InterviewSession, on_delete=models.CASCADE, related_name="evaluations"
    )
    question = models.ForeignKey(
        Question, on_delete=models.CASCADE, related_name="evaluations"
    )
    answer = models.ForeignKey(
        Answer, on_delete=models.CASCADE, related_name="evaluations"
    )

    technical_score = models.FloatField(default=0.0)
    communication_score = models.FloatField(default=0.0)
    confidence_score = models.FloatField(default=0.0)
    completeness_score = models.FloatField(default=0.0)
    relevance_score = models.FloatField(default=0.0)
    overall_score = models.FloatField(default=0.0)

    suggestions = models.TextField(blank=True, default="")
    feedback = models.TextField(blank=True, default="")

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "evaluations"

    def __str__(self) -> str:
        return f"Evaluation({self.overall_score})"


class Transcript(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    session = models.ForeignKey(
        InterviewSession, on_delete=models.CASCADE, related_name="transcripts"
    )
    text = models.TextField()
    is_final = models.BooleanField(default=False)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "transcripts"
        ordering = ["timestamp"]

    def __str__(self) -> str:
        return f"Transcript({self.text[:50]}...)"
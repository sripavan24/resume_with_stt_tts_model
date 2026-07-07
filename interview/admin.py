from django.contrib import admin

from interview.models import Answer, Evaluation, InterviewSession, Question, Resume, Transcript


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("file_name", "uploaded_at")


@admin.register(InterviewSession)
class InterviewSessionAdmin(admin.ModelAdmin):
    list_display = ("id", "resume", "started_at", "is_completed", "overall_score")


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ("session", "text", "question_type", "difficulty", "order")


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ("session", "question", "transcript", "started_at")


@admin.register(Evaluation)
class EvaluationAdmin(admin.ModelAdmin):
    list_display = ("session", "question", "overall_score", "created_at")


@admin.register(Transcript)
class TranscriptAdmin(admin.ModelAdmin):
    list_display = ("session", "text", "is_final", "timestamp")

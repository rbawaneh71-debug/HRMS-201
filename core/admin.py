
from django.contrib import admin

from core.models import (
    Department,
    JobPosition,
    Candidate,
    Resume,
    ScreeningResult,
    InterviewQuestionSet,
    InterviewSession,
    InterviewAnswer,
    AnswerEvaluation,
)


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ("id", "name", "created_at")
    search_fields = ("name",)
    ordering = ("name",)


@admin.register(JobPosition)
class JobPositionAdmin(admin.ModelAdmin):
    list_display = ("id", "title", "department", "created_at")
    search_fields = ("title", "department__name")
    list_filter = ("department",)


@admin.register(Candidate)
class CandidateAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "email", "phone", "created_at")
    search_fields = ("full_name", "email", "phone")


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("id", "candidate", "file", "uploaded_at")
    search_fields = ("candidate__full_name", "candidate__email")
    list_filter = ("uploaded_at",)


@admin.register(ScreeningResult)
class ScreeningResultAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "candidate",
        "job_position",
        "score",
        "recommendation",
        "generated_at",
    )
    search_fields = (
        "candidate__full_name",
        "job_position__title",
    )
    list_filter = ("recommendation", "generated_at")


@admin.register(InterviewQuestionSet)
class InterviewQuestionSetAdmin(admin.ModelAdmin):
    list_display = (
        "id",
        "candidate",
        "job_position",
        "screening_result",
        "generated_at",
    )
    search_fields = (
        "candidate__full_name",
        "job_position__title",
    )

    @admin.register(InterviewSession)
    class InterviewSessionAdmin(admin.ModelAdmin):
        list_display = (
            "id",
            "candidate",
            "job_position",
            "status",
            "current_index",
            "created_at",
        )

        list_filter = (
            "status",
            "job_position",
            "created_at",
        )

        search_fields = (
            "candidate__full_name",
            "candidate_number",
        )

    @admin.register(InterviewAnswer)
    class InterviewAnswerAdmin(admin.ModelAdmin):
        list_display = (
            "id",
            "session",
            "order",
            "category",
            "answered_at",
        )

        list_filter = (
            "category",
            "answered_at",
        )

        search_fields = (
            "question_text",
            "answer_text",
        )

    @admin.register(AnswerEvaluation)
    class AnswerEvaluationAdmin(admin.ModelAdmin):
        list_display = (
            "id",
            "session",
            "interview_score",
            "final_score",
            "final_recommendation",
            "generated_at",
        )

        list_filter = (
            "final_recommendation",
            "generated_at",
        )


    list_filter = ("job_position", "generated_at")


# Register your models here.

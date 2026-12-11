from rest_framework import serializers

from core.models import (
    InterviewSession,
    InterviewAnswer,
    AnswerEvaluation,
)


class InterviewAnswerSerializer(serializers.ModelSerializer):

    class Meta:
        model = InterviewAnswer

        fields = [
            "id",
            "order",
            "category",
            "question_text",
            "answer_text",
            "answered_at",
        ]

        read_only_fields = fields


class AnswerEvaluationSerializer(serializers.ModelSerializer):

    class Meta:
        model = AnswerEvaluation

        fields = [
            "id",
            "session",
            "per_answer",
            "interview_score",
            "final_score",
            "strengths",
            "concerns",
            "final_recommendation",
            "summary",
            "raw_report",
            "generated_at",
        ]

        read_only_fields = fields


class InterviewSessionSerializer(serializers.ModelSerializer):

    candidate_name = serializers.CharField(
        source="candidate.full_name",
        read_only=True,
    )

    job_position_title = serializers.CharField(
        source="job_position.title",
        read_only=True,
    )

    total_questions = serializers.IntegerField(
        read_only=True,
    )

    answers = InterviewAnswerSerializer(
        many=True,
        read_only=True,
    )

    evaluation = AnswerEvaluationSerializer(
        read_only=True,
    )

    class Meta:
        model = InterviewSession

        fields = [
            "id",
            "candidate",
            "candidate_name",
            "job_position",
            "job_position_title",
            "question_set",
            "screening_result",
            "questions",
            "current_index",
            "total_questions",
            "status",
            "candidate_number",
            "hr_number",
            "created_at",
            "started_at",
            "completed_at",
            "answers",
            "evaluation",
        ]

        read_only_fields = fields


class SendInterviewSerializer(serializers.Serializer):

    candidate_id = serializers.IntegerField(
        min_value=1,
    )

    job_position_id = serializers.IntegerField(
        min_value=1,
    )


class RecordAnswerSerializer(serializers.Serializer):

    text = serializers.CharField(
        allow_blank=True,
    )
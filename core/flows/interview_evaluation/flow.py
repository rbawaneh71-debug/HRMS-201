import json
import logging
import math
from crewai.flow import Flow, start
from django.db import transaction

from core.crews import AnswerEvaluationCrew
from core.models import InterviewSession, AnswerEvaluation
from core.utils import parse_json_output

from .schema import InterviewEvaluationState


logger = logging.getLogger(__name__)

VALID_RECOMMENDATIONS = {"hire", "hold", "reject"}


class InterviewEvaluationFlow(Flow[InterviewEvaluationState]):

    @start()
    async def evaluate_answers(self):

        result = await AnswerEvaluationCrew().crew().kickoff_async(
            inputs={
                "job_title": self.state.job_title,
                "job_description": self.state.job_description,
                "required_skills": self.state.required_skills,
                "screening_report": self.state.screening_report,
                "qa_pairs": self.state.qa_pairs,
            }
        )

        try:
            self.state.evaluation_output = parse_json_output(
                result.raw
            )

        except json.JSONDecodeError:
            logger.exception("Invalid JSON returned by Agent 3")

            self.state.evaluation_output = {
                "error": "Invalid JSON returned by answer evaluation agent"
            }

        return self.state.evaluation_output

    @staticmethod
    def _load_inputs_from_db(session_id):

        session = (
            InterviewSession.objects
            .select_related(
                "candidate",
                "job_position",
                "screening_result",
            )
            .get(pk=session_id)
        )

        if session.status != InterviewSession.Status.COMPLETED:
            raise ValueError(
                "Only completed interviews can be evaluated."
            )

        job = session.job_position

        skills = job.required_skills or []

        if isinstance(skills, list):
            required_skills = ", ".join(map(str, skills))
        else:
            required_skills = str(skills)

        screening_report = (
            session.screening_result.raw_report
            if session.screening_result is not None
            else {}
        )

        answers = list(
            session.answers.order_by("order")
        )

        if not answers:
            raise ValueError(
                "No interview answers found."
            )

        if len(answers) != session.total_questions:
            raise ValueError(
                "The interview has incomplete answers."
            )

        qa_pairs = [
            {
                "order": answer.order,
                "category": answer.category,
                "question": answer.question_text,
                "answer": answer.answer_text,
            }
            for answer in answers
        ]

        inputs = {
            "session_id": session.pk,
            "job_title": job.title,
            "job_description": job.description,
            "required_skills": required_skills,
            "screening_report": json.dumps(
                screening_report,
                ensure_ascii=False,
            ),
            "qa_pairs": json.dumps(
                qa_pairs,
                ensure_ascii=False,
            ),
        }

        return session, inputs

    @staticmethod
    def _calculate_final_score(
        screening_score,
        interview_score,
    ):

        interview_score = max(
            0.0, min(100.0, float(interview_score))
        )

        if screening_score is None:
            return round(interview_score, 1)

        screening_score = max(
            0.0, min(100.0, float(screening_score))
        )

        final_score = (
            0.4 * screening_score
            + 0.6 * interview_score
        )

        return round(final_score, 1)

    def _validate_evaluation(self):

        report = self.state.evaluation_output

        if not isinstance(report, dict) or not report or "error" in report:
            raise ValueError("Invalid evaluation report.")

        answers = report.get("answers", [])
        qa_pairs = json.loads(self.state.qa_pairs)

        if not isinstance(answers, list) or not answers:
            raise ValueError("No answer evaluations found.")

        if len(answers) != len(qa_pairs):
            raise ValueError("Incomplete answer evaluation.")

        expected_orders = [
            item["order"] for item in qa_pairs
        ]

        actual_orders = [
            item["order"] for item in answers
        ]

        if actual_orders != expected_orders:
            raise ValueError("Invalid answer order.")

        scores = []

        for answer in answers:

            score = float(answer["score"])

            if not math.isfinite(score) or not 0 <= score <= 10:
                raise ValueError("Invalid answer score.")

            scores.append(score)

        interview_score = round(
            sum(scores) / (len(scores) * 10) * 100,
            1,
        )

        recommendation = str(
            report.get("recommendation", "hold")
        ).lower().strip()

        if recommendation not in VALID_RECOMMENDATIONS:
            recommendation = "hold"

        return interview_score, recommendation

    def _persist_results(self, session):

        report = self.state.evaluation_output

        interview_score, recommendation = (
            self._validate_evaluation()
        )

        screening_score = (
            session.screening_result.score
            if session.screening_result is not None
            else None
        )

        final_score = self._calculate_final_score(
            screening_score,
            interview_score,
        )

        with transaction.atomic():
            session = (
                InterviewSession.objects
                .select_for_update()
                .get(pk=session.pk)
            )

            if session.status != InterviewSession.Status.COMPLETED:
                raise ValueError(
                    "Interview is not available for evaluation."
                )

            evaluation = AnswerEvaluation.objects.create(
                session=session,
                per_answer=report["answers"],
                interview_score=interview_score,
                final_score=final_score,
                strengths=report.get("strengths", []),
                concerns=report.get("concerns", []),
                final_recommendation=recommendation,
                summary=report.get("summary", ""),
                raw_report=report,
            )

            session.status = InterviewSession.Status.EVALUATED

            session.save(update_fields=["status"])

        return evaluation

    def kickoff(self, session_id):

        # STEP 1: Load interview data
        session, inputs = self._load_inputs_from_db(
            session_id
        )

        # STEP 2: Execute Agent 3
        super().kickoff(inputs=inputs)

        # STEP 3: Validate and save evaluation
        evaluation = self._persist_results(session)

        # STEP 4: Return evaluation
        return evaluation
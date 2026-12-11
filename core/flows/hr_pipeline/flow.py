import json

from crewai.flow import Flow, start, listen, router, or_
from django.db import transaction

from core.crews import ResumeScreeningCrew, InterviewQuestionCrew
from core.models import (
    Candidate,
    JobPosition,
    Resume,
    ScreeningResult,
    InterviewQuestionSet,
)
from core.utils import parse_json_output
from core.services import ResumeParser
from .schema import HRPipelineState


VALID_RECOMMENDATIONS = {"proceed", "hold", "reject"}


class HrPipelineFlow(Flow[HRPipelineState]):

    # STEP 1: Screen Resume
    @start()
    async def screen_resume(self):

        result = await ResumeScreeningCrew().crew().kickoff_async(
            inputs={
                "candidate_resume": self.state.candidate_resume,
                "job_title": self.state.job_title,
                "job_description": self.state.job_description,
                "required_skills": self.state.required_skills,
            }
        )

        try:
            self.state.screening_output = parse_json_output(result.raw)
        except json.JSONDecodeError:
            self.state.screening_output = {
                "error": "Invalid JSON returned by screen resume agent"
            }

        return self.state.screening_output

    @router(screen_resume)
    def route_screening(self):

        recommendation = str(
            self.state.screening_output.get(
                "recommendation", "hold"
            )
        ).lower().strip()

        if recommendation not in VALID_RECOMMENDATIONS:
            recommendation = "hold"

        return recommendation

    # STEP 2: Generate Interview Questions
    @listen(or_("proceed", "hold"))
    async def generate_questions(self):

        if "error" in self.state.screening_output:
            self.state.interview_output = {
                "error": "Resume screening failed"
            }
            return self.state.interview_output

        result = await InterviewQuestionCrew().crew().kickoff_async(
            inputs={
                "candidate_resume": self.state.candidate_resume,
                "job_title": self.state.job_title,
                "job_description": self.state.job_description,
                "screening_report": json.dumps(
                    self.state.screening_output
                ),
            }
        )

        try:
            self.state.interview_output = parse_json_output(result.raw)
        except json.JSONDecodeError:
            self.state.interview_output = {
                "error": "Invalid JSON returned by interview agent"
            }

        return self.state.interview_output

    @listen("reject")
    def handle_reject(self):

        self.state.interview_output = {}

        self.state.final_output = {
            "screening_report": self.state.screening_output,
            "interview_questions": None,
        }

        return self.state.final_output
    # STEP 3: Combine Results
    @listen(generate_questions)
    def combine_results(self):

        self.state.final_output = {
            "screening_report": self.state.screening_output,
            "interview_questions": self.state.interview_output,
        }

        return self.state.final_output

    # STEP 4: Load Candidate and Job From Database
    @staticmethod
    def _load_inputs_from_db(candidate_id, job_position_id):

        candidate = Candidate.objects.get(pk=candidate_id)
        job_position = JobPosition.objects.get(pk=job_position_id)

        resume = (
            Resume.objects.filter(candidate=candidate)
            .order_by("-uploaded_at")
            .first()
        )

        if resume is None:
            raise ValueError(
                f"Candidate {candidate.full_name} has no uploaded resume"
            )

        resume_text = ResumeParser.extract_text(resume.file)

        if not resume_text:
            raise ValueError(
                f"Uploaded resume of {candidate.full_name} appears to be empty"
            )

        return candidate, resume_text, job_position

    # STEP 5: Save AI Results To Database
    def _persist_results(self, candidate, job_position):

        report = self.state.screening_output or {}
        questions = self.state.interview_output or {}

        if "error" in report or "error" in questions:
            raise ValueError("Cannot save incomplete AI results")

        recommendation = str(
            report.get("recommendation", "hold")
        ).lower().strip()

        if recommendation not in VALID_RECOMMENDATIONS:
            recommendation = "hold"

        with transaction.atomic():

            screening = ScreeningResult.objects.create(
                candidate=candidate,
                job_position=job_position,
                score=float(report.get("score", 0)),
                strengths=report.get("strengths", []),
                missing_skills=report.get("missing_skills", []),
                recommendation=recommendation,
                summary=report.get("summary", ""),
                raw_report=report,
            )

            question_set = None

            if questions and recommendation != "reject":
                question_set = InterviewQuestionSet.objects.create(
                    candidate=candidate,
                    job_position=job_position,
                    screening_result=screening,
                    technical_questions=questions.get(
                        "technical_questions", []
                    ),
                    behavioral_questions=questions.get(
                        "behavioral_questions", []
                    ),
                    follow_up_questions=questions.get(
                        "follow_up_questions", []
                    ),
                )

        return screening, question_set

    # STEP 6: Run Full Pipeline
    def kickoff(
        self,
        candidate_id=None,
        job_position_id=None,
        candidate_resume="",
        job_title="",
        job_description="",
        required_skills="",
        persist=None,
    ):

        candidate = None
        job_position = None

        # DATABASE MODE
        if candidate_id is not None and job_position_id is not None:

            candidate, resume_text, job_position = (
                self._load_inputs_from_db(
                    candidate_id,
                    job_position_id,
                )
            )

            candidate_resume = resume_text
            job_title = job_position.title
            job_description = job_position.description

            skills = job_position.required_skills or []

            if isinstance(skills, list):
                required_skills = ", ".join(map(str, skills))
            else:
                required_skills = str(skills)

            if persist is None:
                persist = True

        # TEST MODE
        else:
            persist = False

        # Execute Flow
        super().kickoff(
            inputs={
                "candidate_id": candidate_id,
                "job_position_id": job_position_id,
                "candidate_resume": candidate_resume,
                "job_title": job_title,
                "job_description": job_description,
                "required_skills": required_skills,
            }
        )

        # Save results only in database mode
        if persist and candidate is not None and job_position is not None:
            self._persist_results(candidate, job_position)

        return self.state.final_output
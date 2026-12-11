from core.models import (
    InterviewSession,
    InterviewAnswer,
    AnswerEvaluation,
    ScreeningResult,
    InterviewQuestionSet,
)

from django.db import transaction
from django.utils import timezone


class InterviewSessionService:

    # 1. Normalize Phone Number
    @staticmethod
    def normalize_phone(raw: str) -> str:
        phone = (raw or "").strip()

        if phone.lower().startswith("whatsapp:"):
            phone = phone[len("whatsapp:"):]

        phone = phone.replace(" ", "").replace("-", "")

        if phone and not phone.startswith("+"):
            phone = "+" + phone

        return phone

    # 2. Send Interview Invitation
    @staticmethod
    def send_invite(candidate, job_position, hr_number: str = ""):

        screening = (
            ScreeningResult.objects.filter(
                candidate=candidate,
                job_position=job_position,
            )
            .order_by("-generated_at")
            .first()
        )

        if screening is None:
            raise ValueError("Run screening first.")

        if screening.recommendation == "reject":
            raise ValueError(
                "Rejected candidates cannot be interviewed."
            )

        question_set = (
            InterviewQuestionSet.objects.filter(
                candidate=candidate,
                job_position=job_position,
                screening_result=screening,
            )
            .order_by("-generated_at")
            .first()
        )

        if question_set is None:
            raise ValueError("No interview questions found.")

        candidate_number = InterviewSessionService.normalize_phone(
            candidate.phone
        )

        if not candidate_number:
            raise ValueError("Candidate has no phone number.")

        if InterviewSession.objects.filter(
            candidate=candidate,
            status__in=["invited", "in_progress"],
        ).exists():
            raise ValueError(
                "Candidate already has an active interview."
            )

        questions = []

        for category, items in [
            ("technical", question_set.technical_questions),
            ("behavioral", question_set.behavioral_questions),
            ("follow_up", question_set.follow_up_questions),
        ]:
            for text in items:
                questions.append({
                    "category": category,
                    "text": text,
                })

        if not questions:
            raise ValueError("Interview question set is empty.")

        session = InterviewSession.objects.create(
            candidate=candidate,
            job_position=job_position,
            question_set=question_set,
            screening_result=screening,
            questions=questions,
            candidate_number=candidate_number,
            hr_number=hr_number,
            status=InterviewSession.Status.INVITED,
        )

        invite_text = (
            f"Hi {candidate.full_name}, "
            f"you've been invited to a short written interview "
            f"for {job_position.title} "
            f"({session.total_questions} questions). "
            f"Reply START when you're ready."
        )

        return session, invite_text

    # 3. Find Active Interview Session
    @staticmethod
    def find_active_session(from_number: str):

        phone = InterviewSessionService.normalize_phone(
            from_number
        )

        return (
            InterviewSession.objects.filter(
                candidate_number=phone,
                status__in=["invited", "in_progress"],
            )
            .order_by("-created_at")
            .first()
        )

    # 4. Format Interview Question
    @staticmethod
    def format_question(session) -> str:

        question = session.questions[session.current_index]

        return (
            f"Question {session.current_index + 1} "
            f"of {session.total_questions} "
            f"({question['category']}):\n"
            f"{question['text']}"
        )

    # 5. Record Candidate Reply
    @staticmethod
    def record_reply(session, text: str) -> dict:

        text = (text or "").strip()

        with transaction.atomic():

            session = (
                InterviewSession.objects
                .select_for_update()
                .get(pk=session.pk)
            )

            # Case 1: Waiting for START
            if session.status == InterviewSession.Status.INVITED:

                if text.upper() != "START":
                    return {
                        "reply": "Please reply START when you're ready.",
                        "finished": False,
                    }

                session.status = InterviewSession.Status.IN_PROGRESS
                session.started_at = timezone.now()

                session.save(
                    update_fields=["status", "started_at"]
                )

                return {
                    "reply": InterviewSessionService.format_question(
                        session
                    ),
                    "finished": False,
                }

            # Case 2: Interview is not active
            if session.status != InterviewSession.Status.IN_PROGRESS:
                return {
                    "reply": "This interview is no longer active.",
                    "finished": False,
                }

            # Case 3: Empty answer
            if not text:
                return {
                    "reply": (
                        "Please provide an answer.\n\n"
                        + InterviewSessionService.format_question(
                            session
                        )
                    ),
                    "finished": False,
                }

            # Case 4: Save the current answer
            question = session.questions[session.current_index]

            InterviewAnswer.objects.create(
                session=session,
                order=session.current_index + 1,
                category=question["category"],
                question_text=question["text"],
                answer_text=text,
            )

            session.current_index += 1

            # Case 5: Last question answered
            if session.current_index >= session.total_questions:

                session.status = InterviewSession.Status.COMPLETED
                session.completed_at = timezone.now()

                session.save(
                    update_fields=[
                        "current_index",
                        "status",
                        "completed_at",
                    ]
                )

                return {
                    "reply": (
                        "Thank you! Your interview is complete. "
                        "The HR team will review your answers."
                    ),
                    "finished": True,
                }

            # Case 6: Send next question
            session.save(update_fields=["current_index"])

            return {
                "reply": InterviewSessionService.format_question(
                    session
                ),
                "finished": False,
            }

    # 6. Evaluate Completed Interview
    @staticmethod
    def evaluate(session):

        session.refresh_from_db()

        if session.status != InterviewSession.Status.COMPLETED:
            raise ValueError(
                "Only completed interviews can be evaluated."
            )

        from core.flows.interview_evaluation.flow import (
            InterviewEvaluationFlow,
        )

        flow = InterviewEvaluationFlow()

        flow.kickoff(session_id=session.pk)

        session.refresh_from_db()

        return session.evaluation

    # 7. Format Final Evaluation for HR
    @staticmethod
    def format_evaluation_for_hr(session) -> str:

        evaluation = session.evaluation
        screening = session.screening_result

        screening_score = (
            f"{screening.score}/100"
            if screening is not None
            else "N/A"
        )

        strengths = "\n".join(
            f"- {item}" for item in evaluation.strengths
        ) or "None"

        concerns = "\n".join(
            f"- {item}" for item in evaluation.concerns
        ) or "None"

        return (
            f"*Final Interview Evaluation*\n\n"
            f"Candidate: {session.candidate.full_name}\n"
            f"Position: {session.job_position.title}\n\n"
            f"Screening Score: {screening_score}\n"
            f"Interview Score: {evaluation.interview_score}/100\n"
            f"Final Score: {evaluation.final_score}/100\n\n"
            f"Recommendation: "
            f"{evaluation.final_recommendation.upper()}\n\n"
            f"*Strengths:*\n{strengths}\n\n"
            f"*Concerns:*\n{concerns}\n\n"
            f"*Summary:*\n{evaluation.summary}"
        )
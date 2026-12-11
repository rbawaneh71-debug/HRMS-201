import logging
import time
from dataclasses import dataclass
from typing import Optional

from django.conf import settings

from core.services.interview_session_service import InterviewSessionService
from core.services.pipeline_service import PipelineService, ResolutionError
from twilio.base.exceptions import TwilioRestException
logger = logging.getLogger(__name__)

MAX_WHATSAPP_CHARS = 1500

HELP_TEXT = (
    "AI-HRMS bot\n\n"
    "Send one of these:\n"
    "  run <candidate> ; <job> -> screen + interview questions\n"
    "  get <candidate> ; <job> -> fetch the latest stored results\n"
    "  send <candidate> ; <job> -> invite candidate to interview\n\n"
    "Candidate and job can be an id or a name.\n"
    "Examples:\n"
    "  run Jane Doe ; Backend Engineer\n"
    "  get 1 ; 2\n"
    "  send Jane Doe ; Backend Engineer"
)


@dataclass
class ParsedCommand:
    action: Optional[str] = None
    candidate_ref: str = ""
    job_ref: str = ""
    error: str = ""


def split_message(text: str, limit: int = MAX_WHATSAPP_CHARS) -> list:
    return [
        text[i:i + limit]
        for i in range(0, len(text), limit)
    ]


class WhatsAppService:

    # --------------------------------------------------
    # 1. PARSE
    # --------------------------------------------------

    @staticmethod
    def parse(body: str) -> ParsedCommand:

        text = (body or "").strip()

        if not text or text.lower() == "help":
            return ParsedCommand(action="help")

        first_word, _, rest = text.partition(" ")

        if first_word.lower() in ("run", "get", "send"):
            action = first_word.lower()
            text = rest.strip()

        else:
            action = None

        if ";" not in text:
            return ParsedCommand(
                action=None,
                error=(
                    "Please separate the candidate and job with ';'.\n"
                    "Example: run Jane Doe ; Backend Engineer"
                ),
            )

        candidate_ref, _, job_ref = text.partition(";")

        candidate_ref = candidate_ref.strip()
        job_ref = job_ref.strip()

        if not candidate_ref or not job_ref:
            return ParsedCommand(
                action=None,
                error=(
                    "I need BOTH a candidate and a job.\n"
                    "Example: run 1 ; 2"
                ),
            )

        if action is None:
            both_are_ids = (
                candidate_ref.isdigit()
                and job_ref.isdigit()
            )

            action = "get" if both_are_ids else "run"

        return ParsedCommand(
            action=action,
            candidate_ref=candidate_ref,
            job_ref=job_ref,
        )

    # --------------------------------------------------
    # 2. HANDLE
    # --------------------------------------------------

    @staticmethod
    def handle(
        parsed: ParsedCommand,
        from_number: str = "",
    ) -> str:

        if parsed.action == "help":
            return HELP_TEXT

        if parsed.error:
            return (
                "⚠️ " + parsed.error
                + "\n\nSend 'help' for usage."
            )

        if parsed.action not in ("run", "get", "send"):
            return "⚠️ Unknown command. Send 'help' for usage."

        try:
            candidate = PipelineService.resolve_candidate(
                parsed.candidate_ref
            )

            job = PipelineService.resolve_job(
                parsed.job_ref
            )

        except ResolutionError as exc:
            return "⚠️ " + str(exc)

        try:

            # SEND: Invite the candidate to an interview
            if parsed.action == "send":

                if not WhatsAppService.can_send():
                    return (
                        "⚠️ WhatsApp sending is not configured."
                    )

                if not from_number:
                    return (
                        "⚠️ HR phone number is required."
                    )

                session, invite_text = (
                    InterviewSessionService.send_invite(
                        candidate=candidate,
                        job_position=job,
                        hr_number=from_number,
                    )
                )

                try:
                    WhatsAppService.send(
                        f"whatsapp:{session.candidate_number}",
                        invite_text,
                    )
                except TwilioRestException as exc:
                    logger.exception("Twilio invitation request failed")

                    if exc.status in (400, 401, 403, 404, 422, 429):
                        session.status = "cancelled"
                        session.save(update_fields=["status"])

                        return (
                            "⚠️ Invitation request rejected by Twilio. "
                            "The interview session was cancelled. "
                            "You can retry after resolving the issue."
                        )

                    return (
                        "⚠️ Invitation delivery could not be confirmed. "
                        f"Please review session #{session.pk} before retrying."
                    )
                except Exception:
                    logger.exception(
                        "WhatsApp invitation delivery failed"
                    )

                    return (
                        "⚠️ Interview session created, "
                        "but the invitation could not be sent.\n"
                        f"Session ID: {session.id}\n"
                        "Please contact the administrator."
                    )

                return (
                    "Interview invitation sent successfully!\n\n"
                    f"Candidate: {candidate.full_name}\n"
                    f"Position: {job.title}\n"
                    f"Questions: {session.total_questions}\n"
                    f"Session ID: {session.id}\n"
                    "Status: Invited\n\n"
                    "The candidate should reply START."
                )

            # GET: Retrieve stored results
            elif parsed.action == "get":

                screening, questions = PipelineService.latest(
                    candidate,
                    job,
                )

                if screening is None:
                    return (
                        f"No screening found yet for "
                        f"{candidate.full_name} / {job.title}.\n"
                        f"Send: run {candidate.id} ; {job.id}"
                    )

            # RUN: Execute Agent 1 and Agent 2
            elif parsed.action == "run":

                screening, questions = PipelineService.run(
                    candidate,
                    job,
                )

        except ValueError as exc:
            return "⚠️ " + str(exc)

        except Exception:
            logger.exception("WhatsApp command failed")

            return (
                "⚠️ Something went wrong. "
                "Please try again or contact the administrator."
            )

        return WhatsAppService.format_results(
            candidate,
            job,
            screening,
            questions,
        )

    # --------------------------------------------------
    # 3. FORMAT
    # --------------------------------------------------

    @staticmethod
    def format_results(
        candidate,
        job,
        screening,
        questions,
    ) -> str:

        text = _format_screening(
            candidate,
            job,
            screening,
        )

        if screening.recommendation == "reject":

            text += (
                "\n\nNo interview questions: "
                "the candidate was rejected at screening."
            )

        elif questions is not None:

            text += "\n\n" + _format_questions(
                candidate,
                job,
                questions,
            )

        return text

    # --------------------------------------------------
    # 4. TWILIO HELPERS
    # --------------------------------------------------

    @staticmethod
    def is_slow(parsed: ParsedCommand) -> bool:

        return parsed.action == "run"

    @staticmethod
    def can_send() -> bool:

        return bool(
            settings.TWILIO_ACCOUNT_SID
            and settings.TWILIO_AUTH_TOKEN
            and settings.TWILIO_WHATSAPP_FROM
        )

    @staticmethod
    def send(to: str, text: str) -> None:

        from twilio.rest import Client

        client = Client(
            settings.TWILIO_ACCOUNT_SID,
            settings.TWILIO_AUTH_TOKEN,
        )

        pieces = split_message(text)

        for index, piece in enumerate(pieces):

            client.messages.create(
                from_=settings.TWILIO_WHATSAPP_FROM,
                to=to,
                body=piece,
            )

            if index < len(pieces) - 1:
                time.sleep(3)


# ------------------------------------------------------
# PRIVATE FORMATTING HELPERS
# ------------------------------------------------------

def _format_screening(candidate, job, screening) -> str:

    strengths = (
        ", ".join(screening.strengths)
        if screening.strengths
        else "—"
    )

    missing = (
        ", ".join(screening.missing_skills)
        if screening.missing_skills
        else "—"
    )

    score = screening.score

    if float(score).is_integer():
        score = int(score)

    return (
        f"*Screening* — {candidate.full_name} / {job.title}\n"
        f"Score: {score}/100\n"
        f"Recommendation: {screening.get_recommendation_display()}\n"
        f"Strengths: {strengths}\n"
        f"Missing skills: {missing}\n"
        f"Summary: {screening.summary or '—'}"
    )


def _format_questions(candidate, job, questions) -> str:

    def block(title, items):

        if not items:
            return f"{title}:\n  —"

        lines = "\n".join(
            f"  {number}. {q}"
            for number, q in enumerate(items, start=1)
        )

        return f"{title}:\n{lines}"

    return (
        f"*Interview questions* — "
        f"{candidate.full_name} / {job.title}\n"
        + block(
            "Technical",
            questions.technical_questions,
        )
        + "\n"
        + block(
            "Behavioral",
            questions.behavioral_questions,
        )
        + "\n"
        + block(
            "Follow-up",
            questions.follow_up_questions,
        )
    )
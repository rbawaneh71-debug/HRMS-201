import logging

from core.models import (
    Candidate,
    InterviewQuestionSet,
    JobPosition,
    ScreeningResult,
)

logger = logging.getLogger(__name__)


class ResolutionError(ValueError):
    """Raised when a candidate or job position cannot be resolved."""


class PipelineService:

    @staticmethod
    def resolve_candidate(reference) -> Candidate:

        ref = str(reference).strip() if reference is not None else ""

        if not ref:
            raise ResolutionError("No candidate was provided.")

        if ref.isdigit():
            try:
                return Candidate.objects.get(pk=int(ref))
            except Candidate.DoesNotExist:
                raise ResolutionError(
                    f"No candidate found with id {ref}."
                )

        matches = list(
            Candidate.objects.filter(full_name__iexact=ref)
        )

        if not matches:
            matches = list(
                Candidate.objects.filter(full_name__icontains=ref)
            )

        if not matches:
            raise ResolutionError(
                f"No candidate found matching '{ref}'."
            )

        if len(matches) > 1:
            names = ", ".join(
                f"{c.full_name} (id {c.id})"
                for c in matches[:5]
            )

            raise ResolutionError(
                f"Multiple candidates match '{ref}': {names}. "
                "Please send the candidate id instead."
            )

        return matches[0]

    @staticmethod
    def resolve_job(reference) -> JobPosition:

        ref = str(reference).strip() if reference is not None else ""

        if not ref:
            raise ResolutionError("No job position was provided.")

        if ref.isdigit():
            try:
                return JobPosition.objects.get(pk=int(ref))
            except JobPosition.DoesNotExist:
                raise ResolutionError(
                    f"No job position found with id {ref}."
                )

        matches = list(
            JobPosition.objects.filter(title__iexact=ref)
        )

        if not matches:
            matches = list(
                JobPosition.objects.filter(title__icontains=ref)
            )

        if not matches:
            raise ResolutionError(
                f"No job position found matching '{ref}'."
            )

        if len(matches) > 1:
            titles = ", ".join(
                f"{j.title} (id {j.id})"
                for j in matches[:5]
            )

            raise ResolutionError(
                f"Multiple job positions match '{ref}': {titles}. "
                "Please send the job id instead."
            )

        return matches[0]

    @staticmethod
    def run(candidate: Candidate, job_position: JobPosition):

        from core.flows.hr_pipeline.flow import HrPipelineFlow

        logger.info(
            "Starting HR pipeline: candidate_id=%s, job_id=%s",
            candidate.id,
            job_position.id,
        )

        try:
            HrPipelineFlow().kickoff(
                candidate_id=candidate.id,
                job_position_id=job_position.id,
                persist=True,
            )

            return PipelineService.latest(
                candidate,
                job_position,
            )

        except Exception:
            logger.exception(
                "HR pipeline failed: candidate_id=%s, job_id=%s",
                candidate.id,
                job_position.id,
            )
            raise

    @staticmethod
    def latest(candidate: Candidate, job_position: JobPosition):

        screening = (
            ScreeningResult.objects.filter(
                candidate=candidate,
                job_position=job_position,
            )
            .order_by("-generated_at")
            .first()
        )

        if screening is None:
            return None, None

        if screening.recommendation == "reject":
            return screening, None

        questions = (
            InterviewQuestionSet.objects.filter(
                candidate=candidate,
                job_position=job_position,
                screening_result=screening,
            )
            .order_by("-generated_at")
            .first()
        )

        return screening, questions
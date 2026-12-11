import logging

from django.shortcuts import get_object_or_404

from rest_framework import status
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAdminUser

from core.models import (
    Candidate,
    JobPosition,
    InterviewSession,
)

from core.serializers import (
    InterviewSessionSerializer,
    AnswerEvaluationSerializer,
    SendInterviewSerializer,
    RecordAnswerSerializer,
)

from core.services import InterviewSessionService
from core.services.whatsapp import WhatsAppService


logger = logging.getLogger(__name__)


class SendInterviewView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request):

        serializer = SendInterviewSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        candidate = get_object_or_404(
            Candidate,
            pk=serializer.validated_data["candidate_id"],
        )

        job = get_object_or_404(
            JobPosition,
            pk=serializer.validated_data["job_position_id"],
        )

        try:
            session, invite_text = (
                InterviewSessionService.send_invite(
                    candidate,
                    job,
                )
            )

            response_data = {
                "session": InterviewSessionSerializer(
                    session
                ).data,
                "invite_text": invite_text,
            }

            if WhatsAppService.can_send():

                try:
                    WhatsAppService.send(
                        f"whatsapp:{session.candidate_number}",
                        invite_text,
                    )

                except Exception:
                    logger.exception(
                        "WhatsApp invitation failed"
                    )

                    response_data["warning"] = (
                        "Session created, but WhatsApp "
                        "invitation could not be sent."
                    )

            return Response(
                response_data,
                status=status.HTTP_201_CREATED,
            )

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception:
            logger.exception("Interview invitation failed")

            return Response(
                {"error": "Could not create interview."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class InterviewDetailView(APIView):

    permission_classes = [IsAdminUser]

    def get(self, request, pk):

        session = get_object_or_404(
            InterviewSession,
            pk=pk,
        )

        serializer = InterviewSessionSerializer(session)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class RecordAnswerView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request, pk):

        session = get_object_or_404(
            InterviewSession,
            pk=pk,
        )

        serializer = RecordAnswerSerializer(
            data=request.data
        )

        serializer.is_valid(raise_exception=True)

        try:
            result = InterviewSessionService.record_reply(
                session,
                serializer.validated_data["text"],
            )

            session.refresh_from_db()

            return Response(
                {
                    "reply": result["reply"],
                    "finished": result["finished"],
                    "status": session.status,
                },
                status=status.HTTP_200_OK,
            )

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception:
            logger.exception("Recording answer failed")

            return Response(
                {"error": "Could not record answer."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class EvaluateInterviewView(APIView):

    permission_classes = [IsAdminUser]

    def post(self, request, pk):

        session = get_object_or_404(
            InterviewSession,
            pk=pk,
        )

        try:
            evaluation = InterviewSessionService.evaluate(
                session
            )

            serializer = AnswerEvaluationSerializer(
                evaluation
            )

            return Response(
                serializer.data,
                status=status.HTTP_201_CREATED,
            )

        except ValueError as exc:
            return Response(
                {"error": str(exc)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        except Exception:
            logger.exception("Interview evaluation failed")

            return Response(
                {"error": "Could not evaluate interview."},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
import logging
import threading

from django.conf import settings
from django.db import close_old_connections
from django.http import HttpResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt

from twilio.request_validator import RequestValidator

from core.models import InterviewSession
from core.services.interview_session_service import InterviewSessionService
from core.services.whatsapp import WhatsAppService, split_message

logger = logging.getLogger(__name__)


def build_twiml_reply(text: str) -> HttpResponse:

    from twilio.twiml.messaging_response import MessagingResponse

    response = MessagingResponse()

    for piece in split_message(text):
        response.message(piece)

    return HttpResponse(
        str(response),
        content_type="application/xml",
    )


# --------------------------------------------------
# SECURITY
# --------------------------------------------------

def is_authorized_hr(from_number: str) -> bool:

    phone = InterviewSessionService.normalize_phone(
        from_number
    )

    allowed_numbers = {
        InterviewSessionService.normalize_phone(number)
        for number in settings.WHATSAPP_HR_NUMBERS
    }

    return bool(phone and phone in allowed_numbers)


def is_valid_twilio_request(request) -> bool:

    token = settings.TWILIO_AUTH_TOKEN

    signature = request.headers.get(
        "X-Twilio-Signature", ""
    )

    if not token or not signature:
        return False

    validator = RequestValidator(token)

    url = (
        getattr(settings, "TWILIO_WEBHOOK_URL", "")
        or request.build_absolute_uri()
    )

    return validator.validate(
        url,
        request.POST,
        signature,
    )


# --------------------------------------------------
# BACKGROUND SCREENING
# --------------------------------------------------

def run_pipeline_in_background(
    to_number: str,
    parsed,
) -> None:

    close_old_connections()

    try:

        reply_text = WhatsAppService.handle(
            parsed,
            from_number=to_number,
        )

        WhatsAppService.send(
            to_number,
            reply_text,
        )

    except Exception:

        logger.exception(
            "Background WhatsApp job failed"
        )

        try:
            WhatsAppService.send(
                to_number,
                "⚠️ Sorry, the screening job failed.",
            )
        except Exception:
            logger.exception(
                "Failed to send screening error notification"
            )

    finally:
        close_old_connections()


# --------------------------------------------------
# BACKGROUND INTERVIEW EVALUATION
# --------------------------------------------------

def evaluate_interview_in_background(
    session_id: int,
) -> None:

    close_old_connections()

    session = None

    try:

        session = InterviewSession.objects.get(
            pk=session_id
        )

        InterviewSessionService.evaluate(session)

        session.refresh_from_db()

        report = (
            InterviewSessionService.format_evaluation_for_hr(
                session
            )
        )

        if session.hr_number and WhatsAppService.can_send():

            WhatsAppService.send(
                session.hr_number,
                report,
            )

    except Exception:

        logger.exception(
            "Background interview evaluation failed"
        )

        if (
            session is not None
            and session.hr_number
            and WhatsAppService.can_send()
        ):
            try:
                WhatsAppService.send(
                    session.hr_number,
                    "⚠️ Interview processing failed. "
                    "Please check the session in the HRMS.",
                )
            except Exception:
                logger.exception(
                    "Failed to send evaluation error notification"
                )

    finally:
        close_old_connections()


# --------------------------------------------------
# WHATSAPP WEBHOOK
# --------------------------------------------------

@method_decorator(csrf_exempt, name="dispatch")
class TwilioWhatsAppWebhookView(View):

    def get(self, request, *args, **kwargs):

        return HttpResponse(
            "WhatsApp webhook is live. "
            "Set this URL in Twilio."
        )

    def post(self, request, *args, **kwargs):

        # 1. Verify Twilio signature
        if not is_valid_twilio_request(request):

            return HttpResponse(
                "Invalid Twilio signature",
                status=403,
            )

        message_text = request.POST.get("Body", "")
        from_number = request.POST.get("From", "")

        if not from_number:
            return HttpResponse(
                "Missing sender",
                status=400,
            )

        # 2. Check whether sender is a candidate
        session = (
            InterviewSessionService.find_active_session(
                from_number
            )
        )

        if session is not None:

            result = InterviewSessionService.record_reply(
                session,
                message_text,
            )

            # Last answer received
            if result["finished"]:

                threading.Thread(
                    target=evaluate_interview_in_background,
                    args=(session.pk,),
                    daemon=True,
                ).start()

            return build_twiml_reply(
                result["reply"]
            )

        # 3. Only authorized HR can execute commands
        if not is_authorized_hr(from_number):

            return build_twiml_reply(
                "You are not authorized to use HR commands. "
                "If you are a candidate, please contact HR."
            )

        # 4. Parse HR command
        parsed = WhatsAppService.parse(
            message_text
        )

        can_reply_later = (
            WhatsAppService.can_send()
            and from_number
        )

        # 5. Run screening in background
        if WhatsAppService.is_slow(parsed):

            if not can_reply_later:
                return build_twiml_reply(
                    "WhatsApp sending is not configured."
                )

            threading.Thread(
                target=run_pipeline_in_background,
                args=(from_number, parsed),
                daemon=True,
            ).start()

            return build_twiml_reply(
                "Screening started. "
                "I'll send the report and interview "
                "questions here in a moment."
            )

        # 6. Handle get, send and help
        reply_text = WhatsAppService.handle(
            parsed,
            from_number=from_number,
        )

        return build_twiml_reply(reply_text)
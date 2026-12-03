"""سرویس اطلاع‌رسانی: ایمیل و پیامک برای پاسخ مشاور به استعلام."""
import base64
import logging
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings
from django.core.mail import send_mail
from django.utils import timezone

from inquiries.models import InquiryNotification

logger = logging.getLogger(__name__)


def send_sms(phone_number, message):
    """ارسال پیامک؛ خروجی True یعنی ارائه‌دهنده ارسال را پذیرفته است."""
    if settings.SMS_PROVIDER != "twilio":
        # حالت توسعه: به‌جای ارسال واقعی، متن پیامک در لاگ نوشته می‌شود
        logger.info("[SMS console] to %s: %s", phone_number, message)
        return True

    if not (settings.SMS_ACCOUNT_SID and settings.SMS_AUTH_TOKEN and settings.SMS_FROM_NUMBER):
        logger.error("Twilio SMS settings are incomplete")
        return False

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.SMS_ACCOUNT_SID}/Messages.json"
    data = urlencode({"To": phone_number, "From": settings.SMS_FROM_NUMBER, "Body": message}).encode()
    auth = base64.b64encode(f"{settings.SMS_ACCOUNT_SID}:{settings.SMS_AUTH_TOKEN}".encode()).decode()
    request = Request(url, data=data, headers={"Authorization": f"Basic {auth}"})
    try:
        with urlopen(request, timeout=8) as response:
            if response.status < 300:
                logger.info("SMS sent to %s", phone_number)
                return True
    except Exception:
        logger.exception("SMS provider request failed")
    return False


def notify_inquiry_response(inquiry):
    """بعد از پاسخ مشاور، به مشتری ایمیل و (اگر شماره دارد) پیامک می‌فرستد و نتیجه را در InquiryNotification ثبت می‌کند."""
    customer = inquiry.customer
    title = inquiry.property.title

    # ایمیل
    try:
        send_mail(
            "مشاور به درخواست شما پاسخ داد",
            f"مشاور به پیام شما درباره‌ی «{title}» پاسخ داد. برای دیدن پاسخ وارد سایت شوید.",
            settings.DEFAULT_FROM_EMAIL,
            [customer.email],
        )
        InquiryNotification.objects.create(inquiry=inquiry, channel=InquiryNotification.Channel.EMAIL, sent=True)
        inquiry.response_email_sent_at = timezone.now()
        inquiry.save(update_fields=("response_email_sent_at",))
        logger.info("Reply email sent for inquiry #%s to %s", inquiry.pk, customer.email)
    except Exception as error:  # ارسال ناموفق نباید ثبت پاسخ را خراب کند
        InquiryNotification.objects.create(
            inquiry=inquiry, channel=InquiryNotification.Channel.EMAIL, sent=False, error=str(error)[:240]
        )
        logger.exception("Reply email failed for inquiry #%s", inquiry.pk)

    # پیامک
    if customer.phone_number:
        sent = send_sms(customer.phone_number, f"مشاور به پیام شما درباره‌ی «{title}» در سایت املاک پاسخ داد.")
        InquiryNotification.objects.create(
            inquiry=inquiry,
            channel=InquiryNotification.Channel.SMS,
            sent=sent,
            error="" if sent else "SMS provider did not confirm delivery",
        )
        if not sent:
            logger.warning("Reply SMS failed for inquiry #%s", inquiry.pk)
    else:
        logger.info("Customer #%s has no phone number; SMS skipped for inquiry #%s", customer.pk, inquiry.pk)

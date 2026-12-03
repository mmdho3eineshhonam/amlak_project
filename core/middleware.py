"""Middleware ثبت درخواست‌ها در لاگ."""
import logging
import time

logger = logging.getLogger(__name__)

# مسیرهای فایل‌های ثابت و عکس‌ها در لاگ نمی‌آیند تا لاگ شلوغ نشود
SKIPPED_PREFIXES = ("/static/", "/media/")


class RequestLogMiddleware:
    """برای هر درخواست یک خط لاگ می‌نویسد: متد، آدرس، کد پاسخ، کاربر و مدت اجرا."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        started = time.monotonic()
        response = self.get_response(request)
        if not request.path.startswith(SKIPPED_PREFIXES):
            elapsed_ms = (time.monotonic() - started) * 1000
            user = request.user.username if request.user.is_authenticated else "anonymous"
            level = logging.WARNING if response.status_code >= 400 else logging.INFO
            logger.log(level, "%s %s -> %s (%s, %.0f ms)", request.method, request.get_full_path(), response.status_code, user, elapsed_ms)
        return response

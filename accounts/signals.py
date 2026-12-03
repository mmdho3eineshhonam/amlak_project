"""لاگ رویدادهای ورود و خروج با سیگنال‌های آماده‌ی جنگو."""
import logging

from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

logger = logging.getLogger(__name__)


@receiver(user_logged_in)
def log_login(sender, request, user, **kwargs):
    logger.info("User logged in: %s (%s)", user.username, user.role)


@receiver(user_logged_out)
def log_logout(sender, request, user, **kwargs):
    logger.info("User logged out: %s", user.username if user else "unknown")


@receiver(user_login_failed)
def log_login_failed(sender, credentials, request=None, **kwargs):
    logger.warning("Failed login attempt for username: %s", credentials.get("username", "?"))

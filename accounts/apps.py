from django.apps import AppConfig


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Accounts"

    def ready(self):
        # ثبت سیگنال‌های لاگ ورود و خروج هنگام بالا آمدن اپ
        from . import signals  # noqa: F401

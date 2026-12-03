import logging

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin
from .models import EmailVerification, SMSVerification, User

logger = logging.getLogger(__name__)


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    fieldsets = DjangoUserAdmin.fieldsets + (("Profile", {"fields": ("role", "phone_number", "email_verified", "sms_verified")}),)
    list_display = ("username", "email", "role", "is_active", "email_verified", "sms_verified")
    list_filter = ("role", "is_active", "email_verified", "sms_verified")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        logger.info("Admin %s %s user %s", request.user.username, "changed" if change else "created", obj.username)


admin.site.register(EmailVerification)
admin.site.register(SMSVerification)

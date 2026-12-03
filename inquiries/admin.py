import logging

from django.contrib import admin
from .models import ComparisonSelection, Favorite, FavoriteList, Inquiry, InquiryNotification

logger = logging.getLogger(__name__)


@admin.register(Inquiry)
class InquiryAdmin(admin.ModelAdmin):
    list_display = ("id", "property", "customer", "status", "created_at")
    list_filter = ("status", "created_at")
    search_fields = ("property__title", "customer__username", "message")

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        logger.info("Admin %s %s inquiry #%s", request.user.username, "changed" if change else "created", obj.pk)


admin.site.register(Favorite)
admin.site.register(FavoriteList)
admin.site.register(ComparisonSelection)
admin.site.register(InquiryNotification)

import logging

from django.contrib import admin
from .models import Amenity, Property, PropertyImage, PropertyView

logger = logging.getLogger(__name__)


class PropertyImageInline(admin.TabularInline):
    model = PropertyImage
    extra = 0


@admin.register(Property)
class PropertyAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "city", "deal_type", "price", "is_published")
    list_filter = ("deal_type", "property_type", "city", "is_published")
    search_fields = ("title", "city", "neighborhood", "address")
    prepopulated_fields = {"slug": ("title",)}
    inlines = (PropertyImageInline,)

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        logger.info("Admin %s %s property #%s", request.user.username, "changed" if change else "created", obj.pk)

    def delete_model(self, request, obj):
        logger.info("Admin %s deleted property #%s", request.user.username, obj.pk)
        super().delete_model(request, obj)


admin.site.register(Amenity)
admin.site.register(PropertyView)

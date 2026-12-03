import logging

from django.conf import settings
from django.db import models
from django.utils.translation import gettext_lazy as _
from properties.models import Property

logger = logging.getLogger(__name__)


class InquiryQuerySet(models.QuerySet):
    """کوئری‌های آماده‌ی استعلام."""

    def for_agent(self, agent):
        """استعلام‌های مربوط به ملک‌های یک مشاور."""
        return self.filter(property__owner=agent).select_related("property", "customer")

    def for_customer(self, customer):
        """استعلام‌های یک مشتری."""
        return self.filter(customer=customer).select_related("property")

    def awaiting_reply(self):
        """استعلام‌هایی که هنوز پاسخی نگرفته‌اند."""
        return self.filter(agent_response="")


class FavoriteManager(models.Manager):
    def property_ids_for(self, user):
        """شناسه‌ی ملک‌های ذخیره‌شده‌ی کاربر (در همه‌ی لیست‌هایش)."""
        return set(self.filter(user=user).values_list("property_id", flat=True))


class FavoriteListManager(models.Manager):
    def default_for(self, user):
        """لیست پیش‌فرض کاربر؛ اگر هنوز نساخته باشد ساخته می‌شود."""
        favorite_list, created = self.get_or_create(user=user, is_default=True, defaults={"name": "علاقه‌مندی‌ها"})
        if created:
            logger.info("Default favorite list created for user #%s", user.pk)
        return favorite_list


class ComparisonManager(models.Manager):
    def property_ids_for(self, user):
        """شناسه‌ی ملک‌های لیست مقایسه‌ی کاربر، به ترتیب انتخاب."""
        return list(self.filter(user=user).values_list("property_id", flat=True))


class Inquiry(models.Model):
    """درخواست (استعلام) مشتری برای یک ملک و پاسخ مشاور."""

    class Status(models.TextChoices):
        NEW = "new", _("New")
        IN_PROGRESS = "in_progress", _("In progress")
        ANSWERED = "answered", _("Answered")
        CLOSED = "closed", _("Closed")

    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="inquiries")
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inquiries")
    message = models.TextField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    agent_response = models.TextField(blank=True)
    responded_at = models.DateTimeField(null=True, blank=True)
    response_email_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = InquiryQuerySet.as_manager()

    class Meta:
        ordering = ("-created_at",)

    def __str__(self):
        return f"Inquiry #{self.pk} · {self.property}"


class Favorite(models.Model):
    """ملکِ ذخیره‌شده توسط کاربر داخل یک لیست علاقه‌مندی."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorites")
    list = models.ForeignKey("FavoriteList", on_delete=models.CASCADE, related_name="favorites")
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="favorited_by")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = FavoriteManager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=("user", "list", "property"), name="unique_user_favorite")]
        ordering = ("-created_at",)

    def __str__(self):
        return f"{self.user} saved {self.property}"


class FavoriteList(models.Model):
    """لیست علاقه‌مندی‌های نام‌دار هر کاربر."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="favorite_lists")
    name = models.CharField(max_length=80)
    is_default = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = FavoriteListManager()

    class Meta:
        ordering = ("-is_default", "name")
        constraints = [models.UniqueConstraint(fields=("user", "name"), name="unique_favorite_list_name")]

    def __str__(self):
        return self.name


class InquiryNotification(models.Model):
    """سابقه‌ی ارسال ایمیل/پیامک هنگام پاسخ به درخواست."""

    class Channel(models.TextChoices):
        EMAIL = "email", _("Email")
        SMS = "sms", _("SMS")

    inquiry = models.ForeignKey(Inquiry, on_delete=models.CASCADE, related_name="notifications")
    channel = models.CharField(max_length=8, choices=Channel.choices)
    sent = models.BooleanField(default=False)
    error = models.CharField(max_length=240, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.channel} notification for inquiry {self.inquiry_id}"


class ComparisonSelection(models.Model):
    """ملک‌های انتخاب‌شده توسط کاربر برای مقایسه."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comparison_selections")
    property = models.ForeignKey(Property, on_delete=models.CASCADE, related_name="comparison_selections")
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ComparisonManager()

    class Meta:
        constraints = [models.UniqueConstraint(fields=("user", "property"), name="unique_user_comparison_property")]
        ordering = ("created_at",)

    def __str__(self):
        return f"{self.user} compares {self.property}"

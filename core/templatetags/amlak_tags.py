"""فیلتر کمکی قالب‌ها: نمایش فارسی مقدارهای choice مدل‌ها."""
import logging

from django import template

register = template.Library()
logger = logging.getLogger(__name__)

FA = {
    # نوع ملک
    "apartment": "آپارتمان", "house": "خانه", "villa": "ویلا", "land": "زمین",
    # نوع معامله
    "sale": "فروش", "rent": "اجاره",
    # وضعیت استعلام
    "new": "جدید", "in_progress": "در حال بررسی", "answered": "پاسخ داده شد", "closed": "بسته شده",
    # نقش کاربر
    "customer": "مشتری", "agent": "مشاور املاک",
}


@register.filter
def fa(value):
    if value not in FA:
        logger.debug("fa filter: no Persian label for %r", value)
    return FA.get(value, value)

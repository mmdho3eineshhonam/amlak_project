"""فیلتر کمکی قالب‌ها: نمایش فارسی مقدارهای choice مدل‌ها."""
from django import template

register = template.Library()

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
    return FA.get(value, value)

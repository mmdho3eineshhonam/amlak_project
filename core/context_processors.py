"""Context processor: داده‌هایی که در همه‌ی قالب‌ها در دسترس‌اند."""
from .session_utils import get_compare_ids


def compare_counter(request):
    """تعداد ملک‌های لیست مقایسه برای نمایش کنار لینک «مقایسه» در نوار بالا."""
    return {"compare_count": len(get_compare_ids(request))}

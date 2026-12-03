"""ابزارهای مدیریت session: لیست مقایسه‌ی مهمان، ثبت بازدید یکتا، کوکی آخرین جست‌وجو."""
import logging
from urllib.parse import urlencode

from django.conf import settings
from django.db.models import F
from django.http import QueryDict

from accounts.models import User
from inquiries.models import ComparisonSelection
from properties.models import Property, PropertyView

logger = logging.getLogger(__name__)

COMPARE_SESSION_KEY = "comparison_ids"
VIEWED_SESSION_KEY = "viewed_properties"
MAX_COMPARE = 3


# ---------------------------------------------------------------- مقایسه
# مهمان: شناسه‌ی ملک‌ها داخل session نگه داشته می‌شود.
# مشتری واردشده: داخل جدول ComparisonSelection (با خروج و ورود از بین نمی‌رود).

def is_customer(user):
    return user.is_authenticated and user.role == User.Role.CUSTOMER


def get_compare_ids(request):
    """شناسه‌ی ملک‌های لیست مقایسه (برای مهمان از session، برای مشتری از دیتابیس)."""
    if is_customer(request.user):
        return ComparisonSelection.objects.property_ids_for(request.user)
    return list(request.session.get(COMPARE_SESSION_KEY, []))


def toggle_compare(request, prop):
    """ملک را به لیست مقایسه اضافه یا حذف می‌کند. خروجی: 'added'، 'removed' یا 'full'."""
    ids = get_compare_ids(request)
    if prop.pk in ids:
        if is_customer(request.user):
            ComparisonSelection.objects.filter(user=request.user, property=prop).delete()
        else:
            ids.remove(prop.pk)
            request.session[COMPARE_SESSION_KEY] = ids
        logger.info("Property #%s removed from comparison (%s)", prop.pk, _who(request))
        return "removed"
    if len(ids) >= MAX_COMPARE:
        logger.info("Comparison is full, property #%s rejected (%s)", prop.pk, _who(request))
        return "full"
    if is_customer(request.user):
        ComparisonSelection.objects.create(user=request.user, property=prop)
    else:
        request.session[COMPARE_SESSION_KEY] = ids + [prop.pk]
    logger.info("Property #%s added to comparison (%s)", prop.pk, _who(request))
    return "added"


def clear_compare(request):
    if is_customer(request.user):
        ComparisonSelection.objects.filter(user=request.user).delete()
    request.session[COMPARE_SESSION_KEY] = []
    logger.info("Comparison list cleared (%s)", _who(request))


def merge_guest_compare(request, guest_ids, user):
    """بعد از ورود، ملک‌هایی که مهمان در session انتخاب کرده بود به لیست مقایسه‌ی مشتری اضافه می‌شود."""
    if not guest_ids or user.role != User.Role.CUSTOMER:
        return
    existing = ComparisonSelection.objects.property_ids_for(user)
    added = 0
    for property_id in guest_ids:
        if len(existing) + added >= MAX_COMPARE:
            break
        if property_id in existing:
            continue
        if Property.objects.published().filter(pk=property_id).exists():
            ComparisonSelection.objects.create(user=user, property_id=property_id)
            added += 1
    request.session.pop(COMPARE_SESSION_KEY, None)
    logger.info("Guest comparison merged into user #%s: %s property(ies) added", user.pk, added)


def _who(request):
    return request.user.username if request.user.is_authenticated else "guest"


# ---------------------------------------------------------------- بازدید یکتا

def record_property_view(request, prop):
    """هر بازدیدکننده (session) برای هر ملک فقط یک بار شمرده می‌شود؛ بازدید صاحب آگهی شمرده نمی‌شود."""
    if request.user.is_authenticated and request.user == prop.owner:
        return
    if not request.session.session_key:
        request.session.create()
    viewed = request.session.get(VIEWED_SESSION_KEY, [])
    if prop.pk in viewed:
        return
    PropertyView.objects.create(
        property=prop,
        user=request.user if request.user.is_authenticated else None,
        session_key=request.session.session_key,
    )
    Property.objects.filter(pk=prop.pk).update(views_count=F("views_count") + 1)
    request.session[VIEWED_SESSION_KEY] = (viewed + [prop.pk])[-50:]
    logger.debug("New unique view for property #%s (%s)", prop.pk, _who(request))


# ---------------------------------------------------------------- کوکی آخرین جست‌وجو

def remember_last_search(response, query_dict, allowed_keys):
    """فیلترهای جست‌وجو را ۳۰ روز در کوکی نگه می‌دارد تا کاربر بعداً بتواند ادامه بدهد."""
    cleaned = [(key, value) for key, value in query_dict.items() if key in allowed_keys and value]
    if not cleaned:
        return
    response.set_cookie(
        settings.LAST_SEARCH_COOKIE,
        urlencode(cleaned),
        max_age=settings.LAST_SEARCH_COOKIE_AGE,
        httponly=True,
        samesite="Lax",
        secure=not settings.DEBUG,
    )
    logger.debug("last_search cookie set: %s", cleaned)


def read_last_search(request, allowed_keys):
    """مقدار کوکی را می‌خواند و فقط کلیدهای مجاز را نگه می‌دارد (کوکی را نباید کورکورانه باور کرد)."""
    raw = request.COOKIES.get(settings.LAST_SEARCH_COOKIE, "")
    if not raw:
        return ""
    parsed = QueryDict(raw)
    return urlencode([(key, value) for key, value in parsed.items() if key in allowed_keys and value])

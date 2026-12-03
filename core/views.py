"""viewهای پروژه (فاز سوم: افزوده‌شدن Manager، session/cookie، لاگ، پیامک، املاک مشابه و نقشه).

ساختار فایل:
  ۱. صفحات عمومی (خانه، لیست و جزئیات ملک)
  ۲. حساب کاربری (ثبت‌نام، ورود، خروج)
  ۳. مشتری (استعلام، علاقه‌مندی‌ها)
  ۴. مقایسه (مهمان و مشتری)
  ۵. مشاور (مدیریت آگهی‌ها و پاسخ به استعلام‌ها)
"""
import logging
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import User
from inquiries.models import Favorite, FavoriteList, Inquiry
from properties.models import Property, PropertyImage

from .forms import (
    FavoriteListForm,
    InquiryForm,
    InquiryResponseForm,
    LoginForm,
    PropertyForm,
    PropertySearchForm,
    RegistrationForm,
)
from .services import notify_inquiry_response
from .session_utils import (
    COMPARE_SESSION_KEY,
    clear_compare,
    get_compare_ids,
    merge_guest_compare,
    read_last_search,
    record_property_view,
    remember_last_search,
    toggle_compare,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------- توابع کمکی

def require_role(user, role):
    """اگر نقش کاربر با نقش موردنیاز صفحه یکی نباشد، خطای ۴۰۳ می‌دهد."""
    if user.role != role:
        logger.warning("Access denied: user %s (%s) needs role %s", user.username, user.role, role)
        raise PermissionDenied


def card_marks(request):
    """شناسه‌ی ملک‌های ذخیره‌شده و ملک‌های لیست مقایسه (برای نشان دادن وضعیت دکمه‌ها)."""
    user = request.user
    favorite_ids = set()
    if user.is_authenticated and user.role == User.Role.CUSTOMER:
        favorite_ids = Favorite.objects.property_ids_for(user)
    return {"favorite_ids": favorite_ids, "compare_ids": set(get_compare_ids(request))}


def redirect_back(request, fallback):
    """بعد از عمل‌های POST به صفحه‌ی قبلی (پارامتر next) برمی‌گردد."""
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(fallback)


# ---------------------------------------------------------------- ۱. صفحات عمومی

def home(request):
    featured = Property.objects.published().with_photos()[:3]
    last_search = read_last_search(request, PropertySearchForm.base_fields)
    context = {"featured_properties": featured, "last_search": last_search, **card_marks(request)}
    return render(request, "core/home.html", context)


def property_list(request):
    form = PropertySearchForm(request.GET or None)
    properties = Property.objects.published().with_photos()
    searched = False

    if form.is_valid():
        properties = properties.search(form.cleaned_data)
        searched = bool(request.GET)

    context = {"form": form, "properties": properties, **card_marks(request)}
    response = render(request, "properties/list.html", context)
    if searched:
        remember_last_search(response, request.GET, PropertySearchForm.base_fields)
    return response


@require_POST
def forget_last_search(request):
    """کوکی آخرین جست‌وجو را پاک می‌کند."""
    response = redirect_back(request, "home")
    response.delete_cookie(settings.LAST_SEARCH_COOKIE)
    logger.info("last_search cookie deleted")
    return response


def property_detail(request, pk):
    prop = get_object_or_404(Property.objects.with_photos().prefetch_related("amenities").select_related("owner"), pk=pk)
    # آگهی منتشر نشده فقط برای صاحب آن قابل مشاهده است
    if not prop.is_published and prop.owner != request.user:
        logger.warning("Unpublished property #%s requested by %s", prop.pk, request.user)
        raise Http404
    if prop.is_published:
        record_property_view(request, prop)

    marks = card_marks(request)
    context = {
        "property": prop,
        "inquiry_form": InquiryForm(),
        "is_favorite": prop.pk in marks["favorite_ids"],
        "in_compare": prop.pk in marks["compare_ids"],
        "similar_properties": Property.objects.similar_to(prop).with_photos()[:3],
        "has_map_point": prop.latitude is not None and prop.longitude is not None,
        **marks,
    }
    return render(request, "properties/detail.html", context)


# ---------------------------------------------------------------- ۲. حساب کاربری

def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        guest_ids = request.session.get(COMPARE_SESSION_KEY, [])
        user = form.save()
        login(request, user)
        merge_guest_compare(request, guest_ids, user)
        logger.info("New user registered: %s (%s)", user.username, user.role)
        messages.success(request, "ثبت‌نام با موفقیت انجام شد. خوش آمدید!")
        return redirect("agent_properties" if user.role == User.Role.AGENT else "home")
    if request.method == "POST":
        logger.warning("Registration form rejected: %s", list(form.errors))
    return render(request, "accounts/register.html", {"form": form})


class LoginView(DjangoLoginView):
    """ورود؛ مشاور بعد از ورود به صفحه‌ی آگهی‌های خودش می‌رود.

    مدیریت session بعد از ورود:
      - «مرا به خاطر بسپار» تیک خورده: session ۱۴ روز می‌ماند، وگرنه با بستن مرورگر تمام می‌شود.
      - ملک‌هایی که مهمان برای مقایسه انتخاب کرده بود به لیست مقایسه‌ی مشتری منتقل می‌شود.
    """

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        guest_ids = self.request.session.get(COMPARE_SESSION_KEY, [])
        response = super().form_valid(form)  # ورود کاربر (login) در این خط انجام می‌شود
        if form.cleaned_data.get("remember"):
            self.request.session.set_expiry(settings.SESSION_COOKIE_AGE)
        else:
            self.request.session.set_expiry(0)  # تا بستن مرورگر
        merge_guest_compare(self.request, guest_ids, self.request.user)
        return response

    def get_success_url(self):
        url = self.get_redirect_url()
        if url:
            return url
        if self.request.user.role == User.Role.AGENT:
            return reverse("agent_properties")
        return reverse("home")


@require_POST
def logout_view(request):
    logout(request)  # session کاربر پاک می‌شود
    messages.info(request, "از حساب کاربری خارج شدید.")
    return redirect("home")


# ---------------------------------------------------------------- ۳. مشتری

@login_required
@require_POST
def submit_inquiry(request, pk):
    require_role(request.user, User.Role.CUSTOMER)
    prop = get_object_or_404(Property.objects.published(), pk=pk)
    form = InquiryForm(request.POST)
    if form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.property = prop
        inquiry.customer = request.user
        inquiry.save()  # وضعیت پیش‌فرض: «جدید»
        logger.info("Inquiry #%s created by %s for property #%s", inquiry.pk, request.user.username, prop.pk)
        messages.success(request, "پیام شما برای مشاور ارسال شد.")
    else:
        logger.warning("Empty inquiry rejected (user %s, property #%s)", request.user.username, prop.pk)
        messages.error(request, "متن پیام را وارد کنید.")
    return redirect("property_detail", pk=prop.pk)


@login_required
def my_inquiries(request):
    require_role(request.user, User.Role.CUSTOMER)
    inquiries = Inquiry.objects.for_customer(request.user)
    return render(request, "properties/my_inquiries.html", {"inquiries": inquiries})


@login_required
def favorites(request):
    require_role(request.user, User.Role.CUSTOMER)
    lists = FavoriteList.objects.filter(user=request.user).prefetch_related("favorites__property__images")
    return render(request, "properties/favorites.html", {"lists": lists, "list_form": FavoriteListForm()})


@login_required
@require_POST
def favorite_toggle(request, pk):
    """اگر ملک ذخیره شده باشد حذفش می‌کند، وگرنه به لیست پیش‌فرض اضافه‌اش می‌کند."""
    require_role(request.user, User.Role.CUSTOMER)
    prop = get_object_or_404(Property.objects.published(), pk=pk)
    existing = Favorite.objects.filter(user=request.user, property=prop)
    if existing.exists():
        existing.delete()
        logger.info("Property #%s removed from favorites by %s", prop.pk, request.user.username)
        messages.info(request, "ملک از علاقه‌مندی‌ها حذف شد.")
    else:
        Favorite.objects.create(user=request.user, list=FavoriteList.objects.default_for(request.user), property=prop)
        logger.info("Property #%s saved to favorites by %s", prop.pk, request.user.username)
        messages.success(request, "ملک به علاقه‌مندی‌ها اضافه شد.")
    return redirect_back(request, "favorites")


@login_required
@require_POST
def favorite_remove(request, favorite_id):
    require_role(request.user, User.Role.CUSTOMER)
    get_object_or_404(Favorite, pk=favorite_id, user=request.user).delete()
    logger.info("Favorite #%s removed by %s", favorite_id, request.user.username)
    messages.info(request, "ملک از لیست حذف شد.")
    return redirect("favorites")


@login_required
@require_POST
def favorite_list_create(request):
    require_role(request.user, User.Role.CUSTOMER)
    form = FavoriteListForm(request.POST)
    if form.is_valid():
        name = form.cleaned_data["name"].strip()
        if FavoriteList.objects.filter(user=request.user, name=name).exists():
            messages.error(request, "لیستی با این نام دارید.")
        else:
            FavoriteList.objects.create(user=request.user, name=name)
            logger.info("Favorite list '%s' created by %s", name, request.user.username)
            messages.success(request, "لیست جدید ساخته شد.")
    else:
        messages.error(request, "نام لیست معتبر نیست.")
    return redirect("favorites")


# ---------------------------------------------------------------- ۴. مقایسه (مهمان و مشتری)

def _forbid_agents(user):
    """مقایسه‌ی ملک فقط برای مهمان و مشتری است."""
    if user.is_authenticated and user.role == User.Role.AGENT:
        logger.warning("Agent %s tried to use comparison", user.username)
        raise PermissionDenied


def compare(request):
    _forbid_agents(request.user)
    ids = get_compare_ids(request)
    found = {p.pk: p for p in Property.objects.published().with_photos().select_related("owner").filter(pk__in=ids)}
    properties = [found[pk] for pk in ids if pk in found]  # به ترتیب انتخاب
    return render(request, "properties/compare.html", {"properties": properties})


@require_POST
def compare_toggle(request, pk):
    """ملک را به لیست مقایسه اضافه یا از آن حذف می‌کند (حداکثر ۳ ملک)."""
    _forbid_agents(request.user)
    prop = get_object_or_404(Property.objects.published(), pk=pk)
    result = toggle_compare(request, prop)
    if result == "added":
        messages.success(request, "ملک به لیست مقایسه اضافه شد.")
    elif result == "removed":
        messages.info(request, "ملک از لیست مقایسه حذف شد.")
    else:
        messages.error(request, "حداکثر ۳ ملک را می‌توان با هم مقایسه کرد.")
    return redirect_back(request, "compare")


@require_POST
def compare_clear(request):
    _forbid_agents(request.user)
    clear_compare(request)
    return redirect("compare")


# ---------------------------------------------------------------- ۵. مشاور

@login_required
def agent_properties(request):
    require_role(request.user, User.Role.AGENT)
    properties = Property.objects.owned_by(request.user).with_photos()
    return render(request, "studio/properties.html", {"properties": properties})


def _save_property(request, form):
    """ذخیره‌ی آگهی و عکس‌های آپلودشده؛ دکمه‌ی «انتشار» یا «پیش‌نویس» وضعیت انتشار را مشخص می‌کند."""
    prop = form.save(commit=False)
    prop.owner = request.user
    prop.is_published = request.POST.get("publish") == "1"
    if not prop.slug:
        prop.slug = f"home-{uuid4().hex[:10]}"
    prop.save()
    form.save_m2m()
    position = prop.images.count()
    for index, photo in enumerate(form.cleaned_data["photos"]):
        PropertyImage.objects.create(property=prop, image=photo, position=position + index)
    return prop


@login_required
def property_create(request):
    require_role(request.user, User.Role.AGENT)
    form = PropertyForm(request.POST or None, request.FILES or None)
    if request.method == "POST" and form.is_valid():
        prop = _save_property(request, form)
        logger.info("Property #%s created by %s (published=%s)", prop.pk, request.user.username, prop.is_published)
        messages.success(request, "آگهی منتشر شد." if prop.is_published else "آگهی به‌صورت پیش‌نویس ذخیره شد.")
        return redirect("agent_properties")
    if request.method == "POST":
        logger.warning("Property form rejected for %s: %s", request.user.username, list(form.errors))
    return render(request, "studio/property_form.html", {"form": form, "editing": False})


@login_required
def property_edit(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property.objects.owned_by(request.user), pk=pk)  # فقط صاحب آگهی
    form = PropertyForm(request.POST or None, request.FILES or None, instance=prop)
    if request.method == "POST" and form.is_valid():
        _save_property(request, form)
        logger.info("Property #%s updated by %s", prop.pk, request.user.username)
        messages.success(request, "تغییرات ذخیره شد.")
        return redirect("agent_properties")
    if request.method == "POST":
        logger.warning("Property form rejected for %s: %s", request.user.username, list(form.errors))
    return render(request, "studio/property_form.html", {"form": form, "editing": True, "property": prop})


@login_required
def property_delete(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property.objects.owned_by(request.user), pk=pk)
    if request.method == "POST":
        prop.delete()  # عکس‌ها، استعلام‌ها، علاقه‌مندی‌ها و مقایسه‌های مرتبط هم (CASCADE) حذف می‌شوند
        logger.info("Property #%s deleted by %s", pk, request.user.username)
        messages.success(request, "آگهی حذف شد.")
        return redirect("agent_properties")
    return render(request, "studio/property_confirm_delete.html", {"property": prop})


@login_required
@require_POST
def property_publish_toggle(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property.objects.owned_by(request.user), pk=pk)
    prop.is_published = not prop.is_published
    prop.save(update_fields=("is_published", "updated_at"))
    logger.info("Property #%s %s by %s", prop.pk, "published" if prop.is_published else "unpublished", request.user.username)
    messages.success(request, "آگهی منتشر شد." if prop.is_published else "آگهی به پیش‌نویس برگشت.")
    return redirect("agent_properties")


@login_required
@require_POST
def property_image_delete(request, pk, image_id):
    require_role(request.user, User.Role.AGENT)
    image = get_object_or_404(PropertyImage, pk=image_id, property__pk=pk, property__owner=request.user)
    image.delete()
    logger.info("Image #%s of property #%s deleted by %s", image_id, pk, request.user.username)
    messages.info(request, "عکس حذف شد.")
    return redirect("property_edit", pk=pk)


@login_required
def agent_inquiries(request):
    require_role(request.user, User.Role.AGENT)
    inquiries = Inquiry.objects.for_agent(request.user).prefetch_related("notifications")
    rows = [(inquiry, InquiryResponseForm(instance=inquiry)) for inquiry in inquiries]
    return render(request, "studio/inquiries.html", {"rows": rows})


@login_required
@require_POST
def inquiry_respond(request, pk):
    require_role(request.user, User.Role.AGENT)
    inquiry = get_object_or_404(Inquiry.objects.for_agent(request.user), pk=pk)  # فقط استعلام‌های ملک‌های خودش
    form = InquiryResponseForm(request.POST, instance=inquiry)
    if form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.status = Inquiry.Status.ANSWERED
        inquiry.responded_at = timezone.now()
        inquiry.save()
        logger.info("Inquiry #%s answered by %s", inquiry.pk, request.user.username)
        notify_inquiry_response(inquiry)  # ایمیل و پیامک به مشتری
        messages.success(request, "پاسخ ثبت شد و به مشتری اطلاع داده شد.")
    else:
        logger.warning("Empty reply rejected for inquiry #%s", pk)
        messages.error(request, "متن پاسخ را وارد کنید.")
    return redirect("agent_inquiries")

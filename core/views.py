"""viewهای پروژه (فاز دوم).

ساختار فایل:
  ۱. صفحات عمومی (خانه، لیست و جزئیات ملک)
  ۲. حساب کاربری (ثبت‌نام، ورود، خروج)
  ۳. مشتری (استعلام، علاقه‌مندی‌ها، مقایسه)
  ۴. مشاور (مدیریت آگهی‌ها و پاسخ به استعلام‌ها)
"""
from uuid import uuid4

from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView as DjangoLoginView
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.conf import settings
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from accounts.models import User
from inquiries.models import ComparisonSelection, Favorite, FavoriteList, Inquiry, InquiryNotification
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

MAX_COMPARE = 3


# ---------------------------------------------------------------- توابع کمکی

def require_role(user, role):
    """اگر نقش کاربر با نقش موردنیاز صفحه یکی نباشد، خطای ۴۰۳ می‌دهد."""
    if user.role != role:
        raise PermissionDenied


def customer_marks(user):
    """شناسه‌ی ملک‌های ذخیره‌شده و ملک‌های لیست مقایسه‌ی مشتری (برای نشان دادن وضعیت دکمه‌ها)."""
    if user.is_authenticated and user.role == User.Role.CUSTOMER:
        return {
            "favorite_ids": set(Favorite.objects.filter(user=user).values_list("property_id", flat=True)),
            "compare_ids": set(ComparisonSelection.objects.filter(user=user).values_list("property_id", flat=True)),
        }
    return {"favorite_ids": set(), "compare_ids": set()}


def redirect_back(request, fallback):
    """بعد از عمل‌های POST به صفحه‌ی قبلی (پارامتر next) برمی‌گردد."""
    target = request.POST.get("next", "")
    if target and url_has_allowed_host_and_scheme(target, allowed_hosts={request.get_host()}):
        return redirect(target)
    return redirect(fallback)


# ---------------------------------------------------------------- ۱. صفحات عمومی

def home(request):
    featured = Property.objects.filter(is_published=True).prefetch_related("images")[:3]
    context = {"featured_properties": featured, **customer_marks(request.user)}
    return render(request, "core/home.html", context)


def property_list(request):
    form = PropertySearchForm(request.GET or None)
    properties = Property.objects.filter(is_published=True).prefetch_related("images")

    if form.is_valid():
        data = form.cleaned_data
        if data["query"]:
            query = data["query"]
            properties = properties.filter(Q(city__icontains=query) | Q(neighborhood__icontains=query))
        if data["deal_type"]:
            properties = properties.filter(deal_type=data["deal_type"])
        if data["property_type"]:
            properties = properties.filter(property_type=data["property_type"])
        if data["min_price"] is not None:
            properties = properties.filter(price__gte=data["min_price"])
        if data["max_price"] is not None:
            properties = properties.filter(price__lte=data["max_price"])
        if data["min_area"] is not None:
            properties = properties.filter(area_sqm__gte=data["min_area"])
        if data["bedrooms"] is not None:
            properties = properties.filter(bedrooms__gte=data["bedrooms"])
        ordering = {
            "price_low": "price",
            "price_high": "-price",
            "area": "-area_sqm",
        }.get(data["sort"], "-created_at")
        properties = properties.order_by(ordering)

    context = {"form": form, "properties": properties, **customer_marks(request.user)}
    return render(request, "properties/list.html", context)


def property_detail(request, pk):
    prop = get_object_or_404(Property.objects.prefetch_related("images", "amenities"), pk=pk)
    # آگهی منتشر نشده فقط برای صاحب آن قابل مشاهده است
    if not prop.is_published and prop.owner != request.user:
        raise Http404
    marks = customer_marks(request.user)
    context = {
        "property": prop,
        "inquiry_form": InquiryForm(),
        "is_favorite": prop.pk in marks["favorite_ids"],
        "in_compare": prop.pk in marks["compare_ids"],
    }
    return render(request, "properties/detail.html", context)


# ---------------------------------------------------------------- ۲. حساب کاربری

def register(request):
    if request.user.is_authenticated:
        return redirect("home")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        messages.success(request, "ثبت‌نام با موفقیت انجام شد. خوش آمدید!")
        return redirect("agent_properties" if user.role == User.Role.AGENT else "home")
    return render(request, "accounts/register.html", {"form": form})


class LoginView(DjangoLoginView):
    """ورود؛ مشاور بعد از ورود به صفحه‌ی آگهی‌های خودش می‌رود."""

    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def get_success_url(self):
        url = self.get_redirect_url()
        if url:
            return url
        if self.request.user.role == User.Role.AGENT:
            return "/studio/properties/"
        return "/"


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "از حساب کاربری خارج شدید.")
    return redirect("home")


# ---------------------------------------------------------------- ۳. مشتری

@login_required
@require_POST
def submit_inquiry(request, pk):
    require_role(request.user, User.Role.CUSTOMER)
    prop = get_object_or_404(Property, pk=pk, is_published=True)
    form = InquiryForm(request.POST)
    if form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.property = prop
        inquiry.customer = request.user
        inquiry.save()  # وضعیت پیش‌فرض: «جدید»
        messages.success(request, "پیام شما برای مشاور ارسال شد.")
    else:
        messages.error(request, "متن پیام را وارد کنید.")
    return redirect("property_detail", pk=prop.pk)


@login_required
def my_inquiries(request):
    require_role(request.user, User.Role.CUSTOMER)
    inquiries = Inquiry.objects.filter(customer=request.user).select_related("property")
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
    prop = get_object_or_404(Property, pk=pk, is_published=True)
    existing = Favorite.objects.filter(user=request.user, property=prop)
    if existing.exists():
        existing.delete()
        messages.info(request, "ملک از علاقه‌مندی‌ها حذف شد.")
    else:
        default_list, _ = FavoriteList.objects.get_or_create(
            user=request.user, is_default=True, defaults={"name": "علاقه‌مندی‌ها"}
        )
        Favorite.objects.create(user=request.user, list=default_list, property=prop)
        messages.success(request, "ملک به علاقه‌مندی‌ها اضافه شد.")
    return redirect_back(request, "favorites")


@login_required
@require_POST
def favorite_remove(request, favorite_id):
    require_role(request.user, User.Role.CUSTOMER)
    get_object_or_404(Favorite, pk=favorite_id, user=request.user).delete()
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
            messages.success(request, "لیست جدید ساخته شد.")
    else:
        messages.error(request, "نام لیست معتبر نیست.")
    return redirect("favorites")


@login_required
def compare(request):
    require_role(request.user, User.Role.CUSTOMER)
    selections = ComparisonSelection.objects.filter(user=request.user).select_related("property__owner")
    properties = [s.property for s in selections]
    return render(request, "properties/compare.html", {"properties": properties})


@login_required
@require_POST
def compare_toggle(request, pk):
    """ملک را به لیست مقایسه اضافه یا از آن حذف می‌کند (حداکثر ۳ ملک)."""
    require_role(request.user, User.Role.CUSTOMER)
    prop = get_object_or_404(Property, pk=pk, is_published=True)
    existing = ComparisonSelection.objects.filter(user=request.user, property=prop)
    if existing.exists():
        existing.delete()
        messages.info(request, "ملک از لیست مقایسه حذف شد.")
    elif ComparisonSelection.objects.filter(user=request.user).count() >= MAX_COMPARE:
        messages.error(request, "حداکثر ۳ ملک را می‌توان با هم مقایسه کرد.")
    else:
        ComparisonSelection.objects.create(user=request.user, property=prop)
        messages.success(request, "ملک به لیست مقایسه اضافه شد.")
    return redirect_back(request, "compare")


@login_required
@require_POST
def compare_clear(request):
    require_role(request.user, User.Role.CUSTOMER)
    ComparisonSelection.objects.filter(user=request.user).delete()
    return redirect("compare")


# ---------------------------------------------------------------- ۴. مشاور

@login_required
def agent_properties(request):
    require_role(request.user, User.Role.AGENT)
    properties = Property.objects.filter(owner=request.user).prefetch_related("images")
    return render(request, "studio/properties.html", {"properties": properties})


def _save_property(request, form, prop=None):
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
        messages.success(request, "آگهی منتشر شد." if prop.is_published else "آگهی به‌صورت پیش‌نویس ذخیره شد.")
        return redirect("agent_properties")
    return render(request, "studio/property_form.html", {"form": form, "editing": False})


@login_required
def property_edit(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property, pk=pk, owner=request.user)  # فقط صاحب آگهی
    form = PropertyForm(request.POST or None, request.FILES or None, instance=prop)
    if request.method == "POST" and form.is_valid():
        _save_property(request, form, prop)
        messages.success(request, "تغییرات ذخیره شد.")
        return redirect("agent_properties")
    return render(request, "studio/property_form.html", {"form": form, "editing": True, "property": prop})


@login_required
def property_delete(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property, pk=pk, owner=request.user)
    if request.method == "POST":
        prop.delete()  # عکس‌ها، استعلام‌ها، علاقه‌مندی‌ها و مقایسه‌های مرتبط هم (CASCADE) حذف می‌شوند
        messages.success(request, "آگهی حذف شد.")
        return redirect("agent_properties")
    return render(request, "studio/property_confirm_delete.html", {"property": prop})


@login_required
@require_POST
def property_publish_toggle(request, pk):
    require_role(request.user, User.Role.AGENT)
    prop = get_object_or_404(Property, pk=pk, owner=request.user)
    prop.is_published = not prop.is_published
    prop.save(update_fields=("is_published", "updated_at"))
    messages.success(request, "آگهی منتشر شد." if prop.is_published else "آگهی به پیش‌نویس برگشت.")
    return redirect("agent_properties")


@login_required
@require_POST
def property_image_delete(request, pk, image_id):
    require_role(request.user, User.Role.AGENT)
    image = get_object_or_404(PropertyImage, pk=image_id, property__pk=pk, property__owner=request.user)
    image.delete()
    messages.info(request, "عکس حذف شد.")
    return redirect("property_edit", pk=pk)


@login_required
def agent_inquiries(request):
    require_role(request.user, User.Role.AGENT)
    inquiries = Inquiry.objects.filter(property__owner=request.user).select_related("property", "customer")
    rows = [(inquiry, InquiryResponseForm(instance=inquiry)) for inquiry in inquiries]
    return render(request, "studio/inquiries.html", {"rows": rows})


def notify_customer(inquiry):
    """اطلاع‌رسانی پاسخ به مشتری با ایمیل و ثبت نتیجه در InquiryNotification."""
    try:
        send_mail(
            "مشاور به درخواست شما پاسخ داد",
            f"مشاور به پیام شما درباره‌ی «{inquiry.property.title}» پاسخ داد. برای دیدن پاسخ وارد سایت شوید.",
            settings.DEFAULT_FROM_EMAIL,
            [inquiry.customer.email],
        )
        InquiryNotification.objects.create(inquiry=inquiry, channel=InquiryNotification.Channel.EMAIL, sent=True)
        inquiry.response_email_sent_at = timezone.now()
        inquiry.save(update_fields=("response_email_sent_at",))
    except Exception as error:  # ارسال ناموفق نباید ثبت پاسخ را خراب کند
        InquiryNotification.objects.create(
            inquiry=inquiry, channel=InquiryNotification.Channel.EMAIL, sent=False, error=str(error)[:240]
        )


@login_required
@require_POST
def inquiry_respond(request, pk):
    require_role(request.user, User.Role.AGENT)
    inquiry = get_object_or_404(Inquiry, pk=pk, property__owner=request.user)  # فقط استعلام‌های ملک‌های خودش
    form = InquiryResponseForm(request.POST, instance=inquiry)
    if form.is_valid():
        inquiry = form.save(commit=False)
        inquiry.status = Inquiry.Status.ANSWERED
        inquiry.responded_at = timezone.now()
        inquiry.save()
        notify_customer(inquiry)
        messages.success(request, "پاسخ ثبت شد و به مشتری اطلاع داده شد.")
    else:
        messages.error(request, "متن پاسخ را وارد کنید.")
    return redirect("agent_inquiries")

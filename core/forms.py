"""Formهای پروژه (فاز سوم: فیلد «مرا به خاطر بسپار» و لاگ اعتبارسنجی اضافه شد)."""
import logging

from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm

from accounts.models import User
from inquiries.models import FavoriteList, Inquiry
from properties.models import Property

logger = logging.getLogger(__name__)

PROPERTY_TYPE_CHOICES = [
    ("apartment", "آپارتمان"), ("house", "خانه"), ("villa", "ویلا"), ("land", "زمین"),
]
DEAL_TYPE_CHOICES = [("sale", "فروش"), ("rent", "اجاره")]


class LoginForm(AuthenticationForm):
    """ورود با نام کاربری و رمز عبور."""

    username = forms.CharField(label="نام کاربری")
    password = forms.CharField(label="رمز عبور", widget=forms.PasswordInput)
    remember = forms.BooleanField(required=False, label="مرا به خاطر بسپار (۱۴ روز)")


class RegistrationForm(UserCreationForm):
    """ثبت‌نام کاربر جدید؛ کاربر نقش خود (مشتری یا مشاور) را انتخاب می‌کند."""

    email = forms.EmailField(label="ایمیل")
    role = forms.ChoiceField(
        label="نوع حساب",
        choices=[(User.Role.CUSTOMER, "مشتری (خریدار / مستأجر)"), (User.Role.AGENT, "مشاور املاک")],
    )

    class Meta:
        model = User
        fields = ("first_name", "last_name", "username", "email", "phone_number", "role")
        labels = {
            "first_name": "نام",
            "last_name": "نام خانوادگی",
            "username": "نام کاربری",
            "phone_number": "شماره‌ی موبایل",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["password1"].label = "رمز عبور"
        self.fields["password2"].label = "تکرار رمز عبور"
        self.fields["username"].help_text = ""
        self.fields["password1"].help_text = ""

    def clean_email(self):
        email = self.cleaned_data["email"].lower().strip()
        if User.objects.filter(email__iexact=email).exists():
            logger.warning("Registration rejected: duplicate email %s", email)
            raise forms.ValidationError("با این ایمیل قبلاً ثبت‌نام شده است.")
        return email


class PropertySearchForm(forms.Form):
    """فرم جست‌وجو و فیلتر ملک‌ها (با متد GET)."""

    SORT_CHOICES = [
        ("newest", "جدیدترین"),
        ("price_low", "ارزان‌ترین"),
        ("price_high", "گران‌ترین"),
        ("area", "بیشترین متراژ"),
    ]
    query = forms.CharField(required=False, label="شهر یا محله")
    deal_type = forms.ChoiceField(required=False, label="نوع معامله", choices=[("", "خرید یا اجاره")] + DEAL_TYPE_CHOICES)
    property_type = forms.ChoiceField(required=False, label="نوع ملک", choices=[("", "همه‌ی انواع")] + PROPERTY_TYPE_CHOICES)
    min_price = forms.IntegerField(required=False, min_value=0, label="حداقل قیمت")
    max_price = forms.IntegerField(required=False, min_value=0, label="حداکثر قیمت")
    min_area = forms.IntegerField(required=False, min_value=0, label="حداقل متراژ")
    bedrooms = forms.IntegerField(required=False, min_value=0, label="حداقل خواب")
    sort = forms.ChoiceField(required=False, label="مرتب‌سازی", choices=SORT_CHOICES)

    def clean(self):
        cleaned = super().clean()
        low, high = cleaned.get("min_price"), cleaned.get("max_price")
        if low is not None and high is not None and low > high:
            logger.info("Search rejected: min_price %s > max_price %s", low, high)
            self.add_error("max_price", "حداکثر قیمت باید بیشتر از حداقل قیمت باشد.")
        return cleaned


class MultipleFileInput(forms.ClearableFileInput):
    allow_multiple_selected = True


class MultipleImageField(forms.ImageField):
    """فیلد آپلود چند عکس (حداکثر ۱۲ عکس، هر کدام کمتر از ۱۰ مگابایت)."""

    widget = MultipleFileInput

    def clean(self, data, initial=None):
        if not data:
            return []
        files = data if isinstance(data, (list, tuple)) else [data]
        cleaned = []
        for uploaded in files:
            image = super().clean(uploaded, initial)
            if image.size > 10 * 1024 * 1024:
                logger.warning("Upload rejected: %s is larger than 10MB", image.name)
                raise forms.ValidationError("حجم هر عکس باید کمتر از ۱۰ مگابایت باشد.")
            if image.content_type not in ("image/jpeg", "image/png", "image/webp"):
                logger.warning("Upload rejected: %s has type %s", image.name, image.content_type)
                raise forms.ValidationError("فقط عکس JPG، PNG یا WebP بارگذاری کنید.")
            cleaned.append(image)
        return cleaned


class PropertyForm(forms.ModelForm):
    """فرم ثبت و ویرایش آگهی ملک توسط مشاور."""

    photos = MultipleImageField(required=False, label="عکس‌های ملک")

    class Meta:
        model = Property
        exclude = ("owner", "slug", "created_at", "updated_at", "views_count", "is_published")
        labels = {
            "title": "عنوان آگهی",
            "description": "توضیحات",
            "property_type": "نوع ملک",
            "deal_type": "نوع معامله",
            "city": "شهر",
            "neighborhood": "محله",
            "address": "آدرس",
            "area_sqm": "متراژ (متر مربع)",
            "price": "قیمت (تومان؛ برای اجاره: اجاره‌ی ماهانه)",
            "deposit": "ودیعه (فقط اجاره)",
            "bedrooms": "تعداد خواب",
            "bathrooms": "تعداد حمام",
            "built_year": "سال ساخت",
            "cover_image": "لینک عکس شاخص (اختیاری)",
            "amenities": "امکانات",
            "latitude": "عرض جغرافیایی (اختیاری)",
            "longitude": "طول جغرافیایی (اختیاری)",
        }
        widgets = {
            "description": forms.Textarea(attrs={"rows": 5}),
            "amenities": forms.CheckboxSelectMultiple,
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["property_type"].choices = [("", "انتخاب کنید")] + PROPERTY_TYPE_CHOICES
        self.fields["deal_type"].choices = [("", "انتخاب کنید")] + DEAL_TYPE_CHOICES

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("deal_type") == Property.DealType.SALE or cleaned.get("deposit") is None:
            cleaned["deposit"] = 0  # ملک فروشی (یا ودیعه‌ی خالی) یعنی ودیعه ۰
        photos = cleaned.get("photos") or []
        existing = self.instance.images.count() if self.instance.pk else 0
        if existing + len(photos) > 12:
            logger.warning("Too many photos: %s existing + %s new", existing, len(photos))
            self.add_error("photos", "هر ملک حداکثر ۱۲ عکس می‌تواند داشته باشد.")
        return cleaned


class InquiryForm(forms.ModelForm):
    """پیام مشتری به مشاور درباره‌ی یک ملک."""

    class Meta:
        model = Inquiry
        fields = ("message",)
        labels = {"message": "پیام شما"}
        widgets = {"message": forms.Textarea(attrs={"rows": 4})}


class InquiryResponseForm(forms.ModelForm):
    """پاسخ مشاور به استعلام."""

    class Meta:
        model = Inquiry
        fields = ("agent_response",)
        labels = {"agent_response": "پاسخ شما"}
        widgets = {"agent_response": forms.Textarea(attrs={"rows": 3})}

    def clean_agent_response(self):
        text = self.cleaned_data["agent_response"].strip()
        if not text:
            raise forms.ValidationError("متن پاسخ نمی‌تواند خالی باشد.")
        return text


class FavoriteListForm(forms.ModelForm):
    """ساخت لیست جدید علاقه‌مندی."""

    class Meta:
        model = FavoriteList
        fields = ("name",)
        labels = {"name": "نام لیست"}

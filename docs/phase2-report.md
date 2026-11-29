# گزارش فاز دوم

این فاز روی فاز اول ساخته شده و سه کار انجام می‌دهد:

1. تعریف **template**ها، **url**ها و **view**ها
2. تعریف **Form**های موردنیاز
3. **ورود داده‌ی تستی**

مدل‌ها و migrationهای فاز اول بدون هیچ تغییری استفاده شده‌اند.

---

## ۱. URL، View و Template

urlها در `core/urls.py`، viewها در `core/views.py` و قالب‌ها در پوشه‌ی `templates/` هستند. قالب پایه‌ی همه‌ی صفحات `templates/base.html` است و نمایش عکس ملک در `partials/property_photo.html` تعریف شده است.

| آدرس | نام | view | قالب |
|---|---|---|---|
| `/` | `home` | `home` | `core/home.html` |
| `/homes/` | `property_list` | `property_list` | `properties/list.html` |
| `/homes/<int:pk>/` | `property_detail` | `property_detail` | `properties/detail.html` |
| `/accounts/register/` | `register` | `register` | `accounts/register.html` |
| `/accounts/login/` | `login` | `LoginView` | `accounts/login.html` |
| `/accounts/logout/` | `logout` | `logout_view` | `(ریدایرکت)` |
| `/homes/<int:pk>/inquire/` | `submit_inquiry` | `submit_inquiry` | `(ریدایرکت)` |
| `/my/inquiries/` | `my_inquiries` | `my_inquiries` | `properties/my_inquiries.html` |
| `/favorites/` | `favorites` | `favorites` | `properties/favorites.html` |
| `/favorites/lists/new/` | `favorite_list_create` | `favorite_list_create` | `(ریدایرکت)` |
| `/favorites/toggle/<int:pk>/` | `favorite_toggle` | `favorite_toggle` | `(ریدایرکت)` |
| `/favorites/remove/<int:favorite_id>/` | `favorite_remove` | `favorite_remove` | `(ریدایرکت)` |
| `/compare/` | `compare` | `compare` | `properties/compare.html` |
| `/compare/toggle/<int:pk>/` | `compare_toggle` | `compare_toggle` | `(ریدایرکت)` |
| `/compare/clear/` | `compare_clear` | `compare_clear` | `(ریدایرکت)` |
| `/studio/properties/` | `agent_properties` | `agent_properties` | `studio/properties.html` |
| `/studio/properties/new/` | `property_create` | `property_create` | `studio/property_form.html` |
| `/studio/properties/<int:pk>/edit/` | `property_edit` | `property_edit` | `studio/property_form.html` |
| `/studio/properties/<int:pk>/delete/` | `property_delete` | `property_delete` | `studio/property_confirm_delete.html` |
| `/studio/properties/<int:pk>/publish/` | `property_publish_toggle` | `property_publish_toggle` | `(ریدایرکت)` |
| `/studio/properties/<int:pk>/photos/<int:image_id>/delete/` | `property_image_delete` | `property_image_delete` | `(ریدایرکت)` |
| `/studio/inquiries/` | `agent_inquiries` | `agent_inquiries` | `studio/inquiries.html` |
| `/studio/inquiries/<int:pk>/reply/` | `inquiry_respond` | `inquiry_respond` | `(ریدایرکت)` |

### محدودیت نقش‌ها
هر view مخصوص یک نقش، با `@login_required` شروع می‌شود و بعد تابع ساده‌ی `require_role` را صدا می‌زند که اگر نقش کاربر درست نباشد خطای ۴۰۳ می‌دهد. مشاور فقط به آگهی‌ها و استعلام‌های خودش دسترسی دارد (`get_object_or_404(..., owner=request.user)`).

### ارتباط با فرایندهای فاز اول
| فرایند | view های اصلی |
|---|---|
| ۱) استعلام و پاسخ مشاور | `submit_inquiry`, `my_inquiries`, `agent_inquiries`, `inquiry_respond` (+ تابع `notify_customer`) |
| ۲) انتشار و مدیریت آگهی | `property_create`, `property_edit`, `property_publish_toggle`, `property_delete`, `property_image_delete`, `agent_properties` |
| ۳) ثبت‌نام و ورود | `register`, `LoginView`, `logout_view` (تأیید ایمیل و پیامک مربوط به فاز بعد است) |
| ۴) مقایسه‌ی ملک‌ها | `compare`, `compare_toggle` (حداکثر ۳ ملک), `compare_clear` |
| ۵) علاقه‌مندی‌ها | `favorites`, `favorite_toggle`, `favorite_remove`, `favorite_list_create` |

---

## ۲. Formها (`core/forms.py`)

| فرم | کاربرد | اعتبارسنجی |
|---|---|---|
| `LoginForm` | ورود | از `AuthenticationForm` جنگو |
| `RegistrationForm` | ثبت‌نام (انتخاب نقش مشتری/مشاور) | ایمیل یکتا؛ رمزها یکسان |
| `PropertySearchForm` | فیلتر و مرتب‌سازی ملک‌ها (GET) | حداقل قیمت نباید از حداکثر بیشتر باشد |
| `PropertyForm` | ثبت/ویرایش آگهی (ModelForm) | حداکثر ۱۲ عکس، هر عکس زیر ۱۰ مگابایت، فقط JPG/PNG/WebP؛ ودیعه‌ی ملک فروشی ۰ می‌شود |
| `InquiryForm` | پیام مشتری به مشاور | متن اجباری |
| `InquiryResponseForm` | پاسخ مشاور | پاسخ خالی پذیرفته نمی‌شود |
| `FavoriteListForm` | ساخت لیست علاقه‌مندی | نام لیست برای هر کاربر یکتا (در view بررسی می‌شود) |

---

## ۳. داده‌ی تستی

دستور `python manage.py seed_demo` (فایل `core/management/commands/seed_demo.py`) هنگام بالا آمدن داکر توسط `docker-entrypoint.sh` اجرا می‌شود. چندبار اجرا شدنش داده‌ی تکراری نمی‌سازد.

رمز همه‌ی کاربران تستی: `amlak-demo-2026`

| داده | تعداد | جزئیات |
|---|---|---|
| مشاور | ۲ | `agent` (آرمان کریمی)، `agent2` (سارا موسوی) |
| مشتری | ۳ | `customer`، `customer2`، `customer3` |
| امکانات ملک | ۸ | آسانسور، پارکینگ اختصاصی، بالکن، ... |
| ملک | ۸ | ۷ آگهی منتشرشده (خرید و اجاره؛ آپارتمان/خانه/ویلا) و ۱ پیش‌نویس؛ هر کدام با یک عکس (`PropertyImage`) |
| استعلام | ۴ | وضعیت‌های جدید، در حال بررسی، پاسخ‌داده‌شده، بسته‌شده |
| سابقه‌ی اعلان | ۱ | ایمیل موفق برای استعلام پاسخ‌داده‌شده |
| لیست علاقه‌مندی | ۳ | لیست پیش‌فرض و لیست «برای اجاره» برای `customer`، و یک لیست برای `customer2` |
| مقایسه | ۳ | ۳ ملک برای `customer` |

---

## ۴. مواردی که عمداً در این فاز نیست
مدیریت‌کننده‌ها (Manager)، مدیریت cookie و session، لاگ، تأیید کاربر با ایمیل/پیامک، تست‌ها، بهینه‌سازی قالب‌ها، صفحه‌بندی، AJAX، دسترسی مبتنی بر Permission و داشبورد اختصاصی، مربوط به فازهای ۳ و ۴ هستند.

نتیجه‌ی این انتخاب‌ها: مقایسه و علاقه‌مندی فقط برای مشتری واردشده و در پایگاه‌داده است (بدون session مهمان)؛ ثبت بازدید ملک (`PropertyView`) هنوز انجام نمی‌شود؛ ایمیل پاسخ مشاور با بک‌اند console ارسال می‌شود، یعنی متنش در لاگ داکر چاپ می‌شود.

---

## ۵. اجرا
```sh
docker compose up --build
```
سایت: <http://localhost:8000/> — ادمین: <http://localhost:8000/admin/> (ساخت ادمین: `docker compose exec web python manage.py createsuperuser`)

سناریوی پیشنهادی: ورود با `customer` ← فیلتر ملک‌ها ← ذخیره و مقایسه ← ارسال پیام به مشاور ← خروج و ورود با `agent` ← مشاهده‌ی استعلام در «استعلام‌ها» و پاسخ دادن (متن ایمیل در `docker compose logs web`) ← ثبت یک آگهی جدید به‌صورت پیش‌نویس و بعد انتشار آن.

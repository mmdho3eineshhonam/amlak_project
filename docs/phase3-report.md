# گزارش فاز سوم

این فاز در ادامه‌ی فاز دوم نوشته شده و موارد زیر را اضافه می‌کند:

1. تعریف **Manager**ها
2. مدیریت **session** و **cookie**
3. اضافه کردن **log** به همه‌ی بخش‌های پروژه
4. سه قابلیت انتخابی: **ارسال ایمیل و پیامک هنگام پاسخ**، **پیشنهاد املاک مشابه** و **نمایش ملک روی نقشه**

مدل‌ها (فیلدها و جدول‌ها) و migrationهای فاز اول بدون تغییر مانده‌اند: Managerها جدولی نمی‌سازند و فایل migration جدید لازم نیست (با `python manage.py makemigrations --check` تأیید شده است).

---

## ۱. Managerها

Manager همان چیزی است که با `Property.objects` به آن دسترسی داریم. به‌جای اینکه فیلترها در viewها تکرار شوند، یک بار داخل مدل‌ها تعریف شده‌اند و پشت‌سرهم زنجیر می‌شوند، مثلاً `Property.objects.published().with_photos().search(...)`.

| مدل | نام Manager / QuerySet | متدها | کاربرد |
|---|---|---|---|
| `Property` | `PropertyManager` + `PropertyQuerySet` | `published()` | فقط آگهی‌های منتشرشده |
| | | `owned_by(user)` | آگهی‌های یک مشاور |
| | | `with_photos()` | خواندن یکجای عکس‌ها (`prefetch_related`) |
| | | `with_map_point()` | ملک‌های دارای مختصات |
| | | `search(filters)` | فیلتر و مرتب‌سازی فرم جست‌وجو (قبلاً داخل view بود) |
| | | `similar_to(property)` | املاک مشابه (قابلیت ب) |
| `Inquiry` | `InquiryQuerySet.as_manager()` | `for_agent(user)`, `for_customer(user)`, `awaiting_reply()` | استعلام‌های مشاور / مشتری / بدون پاسخ |
| `Favorite` | `FavoriteManager` | `property_ids_for(user)` | ملک‌های ذخیره‌شده‌ی کاربر |
| `FavoriteList` | `FavoriteListManager` | `default_for(user)` | لیست پیش‌فرض کاربر (اگر نبود ساخته می‌شود) |
| `ComparisonSelection` | `ComparisonManager` | `property_ids_for(user)` | ملک‌های لیست مقایسه |

فایل‌ها: `properties/models.py`، `inquiries/models.py`. استفاده در `core/views.py`.

---

## ۲. Session و Cookie

### Session (سمت سرور، با کوکی `sessionid`)
| کاربرد | محل | توضیح |
|---|---|---|
| لیست مقایسه‌ی مهمان | `core/session_utils.py` | مهمان (بدون ورود) تا ۳ ملک را در session مقایسه می‌کند. کلید: `comparison_ids` |
| انتقال لیست بعد از ورود/ثبت‌نام | `merge_guest_compare` | ملک‌های session به جدول `ComparisonSelection` مشتری منتقل می‌شود (حداکثر ۳) |
| شمارش بازدید یکتا | `record_property_view` | هر بازدیدکننده برای هر ملک فقط یک بار در `PropertyView` و `views_count` شمرده می‌شود. بازدید صاحب آگهی شمرده نمی‌شود. کلید: `viewed_properties` |
| «مرا به خاطر بسپار» | `LoginView.form_valid` | تیک خورده: session ۱۴ روز می‌ماند؛ نخورده: با بستن مرورگر تمام می‌شود (`set_expiry`) |
| پاک شدن session | `logout_view` | `logout()` کل session را پاک می‌کند |
| تعداد مقایسه در نوار بالا | `core/context_processors.py` | `compare_counter` در همه‌ی قالب‌ها |

### Cookie
| کوکی | محل | توضیح |
|---|---|---|
| `sessionid` / `csrftoken` | `config/settings.py` | `HTTPONLY`، `SAMESITE=Lax`، عمر ۱۴ روز؛ `SECURE` وقتی `DEBUG` خاموش است |
| `last_search` | `remember_last_search` | فیلترهای آخرین جست‌وجو ۳۰ روز در کوکی (httponly) نگه داشته می‌شود و در صفحه‌ی اصلی لینک «ادامه‌ی آخرین جست‌وجو» می‌آید. مقدار کوکی هنگام خواندن فقط با کلیدهای مجاز فرم پذیرفته می‌شود (`read_last_search`). دکمه‌ی «فراموش کن» آن را پاک می‌کند (`forget_last_search`) |

---

## ۳. Log

تنظیمات در `config/settings.py` (بخش `LOGGING`): هر اپ (`accounts`، `properties`، `inquiries`، `core`) یک logger دارد و پیام‌ها هم در کنسول (`docker compose logs web`) و هم در فایل `logs/amlak.log` (چرخشی، ۱ مگابایت × ۳ فایل) نوشته می‌شوند. سطح لاگ با متغیر `DJANGO_LOG_LEVEL` (پیش‌فرض `INFO`) عوض می‌شود. پوشه‌ی `logs/` در `.gitignore` است.

| بخش | فایل | چه چیزی لاگ می‌شود |
|---|---|---|
| هر درخواست | `core/middleware.py` | متد، آدرس، کد پاسخ، کاربر و مدت اجرا (خطاهای ۴xx/۵xx با سطح WARNING) |
| viewها | `core/views.py` | ثبت‌نام، استعلام، علاقه‌مندی، آگهی (ساخت/ویرایش/حذف/انتشار)، پاسخ مشاور، دسترسی ممنوع |
| فرم‌ها | `core/forms.py` | ایمیل تکراری، عکس نامعتبر، قیمت نامعتبر، تعداد عکس زیاد |
| سرویس اعلان | `core/services.py` | ارسال ایمیل و پیامک، خطاها |
| session و کوکی | `core/session_utils.py` | مقایسه، بازدید یکتا، کوکی جست‌وجو |
| ورود و خروج | `accounts/signals.py` | سیگنال‌های `user_logged_in` / `user_logged_out` / `user_login_failed` |
| Managerها | `properties/models.py`، `inquiries/models.py` | فیلترهای جست‌وجو، املاک مشابه، ساخت لیست پیش‌فرض |
| ادمین | `accounts/admin.py`، `properties/admin.py`، `inquiries/admin.py` | تغییرها در پنل ادمین |
| فیلتر قالب | `core/templatetags/amlak_tags.py` | مقدار بدون برچسب فارسی |
| داده‌ی تستی | `core/management/commands/seed_demo.py` | ساخته‌شدن کاربران و ملک‌ها |

---

## ۴. قابلیت‌های انتخابی

### الف) ایمیل و پیامک هنگام پاسخ مشاور (`core/services.py`)
بعد از ثبت پاسخ، `notify_inquiry_response` برای مشتری ایمیل می‌فرستد و اگر شماره‌ی موبایل داشته باشد پیامک هم می‌فرستد. نتیجه‌ی هر کانال در `InquiryNotification` ثبت می‌شود و مشاور آن را زیر هر استعلام می‌بیند («ایمیل: ارسال شد / پیامک: ناموفق»). شکست ارسال، ثبت پاسخ را خراب نمی‌کند.
- ایمیل پیش‌فرض با بک‌اند console است: متن در `docker compose logs web` چاپ می‌شود.
- پیامک با `SMS_PROVIDER=console` (پیش‌فرض) فقط در لاگ نوشته می‌شود. برای ارسال واقعی با Twilio: `SMS_PROVIDER=twilio` و `SMS_ACCOUNT_SID`، `SMS_AUTH_TOKEN`، `SMS_FROM_NUMBER`.

### ب) املاک مشابه
صفحه‌ی جزئیات تا ۳ ملک منتشرشده‌ی هم‌شهر، هم‌نوع و با همان نوع معامله را نشان می‌دهد (`Property.objects.similar_to`).

### ج) نمایش ملک روی نقشه
اگر ملک مختصات (عرض و طول جغرافیایی) داشته باشد، در صفحه‌ی جزئیات نقشه‌ی OpenStreetMap با کتابخانه‌ی Leaflet نمایش داده می‌شود. مختصات را مشاور در فرم ثبت آگهی وارد می‌کند. نقشه به اینترنت نیاز دارد؛ بدون آن لینک «مشاهده در OpenStreetMap» کنارش می‌ماند.

---

## ۵. تغییر در فایل‌ها نسبت به فاز دوم

| نوع | فایل‌ها |
|---|---|
| جدید | `core/services.py`، `core/session_utils.py`، `core/middleware.py`، `core/context_processors.py`، `accounts/signals.py`، `docs/phase3-report.md` |
| تغییر کرده | `config/settings.py`، `core/views.py`، `core/forms.py`، `core/urls.py`، `core/templatetags/amlak_tags.py`، `core/management/commands/seed_demo.py`، `properties/models.py`، `inquiries/models.py`، `*/admin.py`، `accounts/apps.py`، قالب‌های `base`، `home`، `login`، `compare`، `detail`، `property_card`، `studio/inquiries` و `site.css` |

تغییرات رفتاری نسبت به فاز دوم: مقایسه برای مهمان هم باز شد (مشاور هنوز دسترسی ندارد)، بازدید ملک شمرده می‌شود، و ورود فیلد «مرا به خاطر بسپار» دارد.

## ۶. آنچه برای فاز چهارم می‌ماند
تأیید کاربر با ایمیل و پیامک، تست‌ها، بهینه‌سازی قالب‌ها، Permission، Pagination، AJAX/Fetch، داشبورد اختصاصی هر نوع کاربر و تکمیل گزارش.

## ۷. داده‌ی تستی جدید
مختصات نقشه برای هر ۸ ملک (دو جفت ملک مشابه: آپارتمان‌های فروشی نیاوران و سعادت‌آباد، آپارتمان‌های اجاره‌ای جردن و الهیه، و دو خانه‌ی لواسان و ولنجک)، و ثبت اعلان پیامکی برای استعلام پاسخ‌داده‌شده.

## ۸. اجرا و تست
```sh
docker compose up --build
```
- مقایسه‌ی مهمان: بدون ورود ۳ ملک را «مقایسه» کنید؛ بعد با `customer2` وارد شوید و لیست به حسابتان منتقل می‌شود.
- «مرا به خاطر بسپار»: با و بدون تیک وارد شوید و مرورگر را ببندید/باز کنید.
- کوکی جست‌وجو: در `/homes/` فیلتر بزنید، به صفحه‌ی اصلی بروید و لینک «ادامه‌ی آخرین جست‌وجو» را ببینید.
- ایمیل و پیامک: با `agent` به استعلام پاسخ بدهید؛ سپس `docker compose logs web --tail 30` را ببینید.
- املاک مشابه و نقشه: صفحه‌ی ملک «آپارتمان نورگیر در نیاوران».
- لاگ‌ها: `docker compose logs web` یا فایل `logs/amlak.log` در پوشه‌ی پروژه.

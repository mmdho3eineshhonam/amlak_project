"""ورود داده‌ی تستی (فاز دوم؛ در فاز سوم مختصات نقشه، اعلان پیامکی و لاگ اضافه شد): کاربران، امکانات، ملک‌ها و عکس‌هایشان، استعلام‌ها، علاقه‌مندی‌ها و مقایسه.

این دستور idempotent است: چندبار اجرا شود، داده‌ی تکراری ساخته نمی‌شود.
اجرا:  python manage.py seed_demo
(هنگام بالا آمدن داکر، docker-entrypoint.sh خودش آن را اجرا می‌کند.)
"""
import logging
from datetime import timedelta

from django.conf import settings
from django.core.files import File
from django.core.management.base import BaseCommand
from django.utils import timezone

from accounts.models import User
from inquiries.models import ComparisonSelection, Favorite, FavoriteList, Inquiry, InquiryNotification
from properties.models import Amenity, Property, PropertyImage

logger = logging.getLogger(__name__)

PASSWORD = "amlak-demo-2026"
PHOTO_DIR = settings.BASE_DIR / "static" / "images" / "homes"

# نام کاربری، ایمیل، نام، نام خانوادگی، موبایل، نقش
USERS = [
    ("agent", "agent@example.com", "آرمان", "کریمی", "09121110001", User.Role.AGENT),
    ("agent2", "agent2@example.com", "سارا", "موسوی", "09121110002", User.Role.AGENT),
    ("customer", "customer@example.com", "ندا", "احمدی", "09120000000", User.Role.CUSTOMER),
    ("customer2", "customer2@example.com", "رضا", "صادقی", "09123330002", User.Role.CUSTOMER),
    ("customer3", "customer3@example.com", "مینا", "رحیمی", "09123330003", User.Role.CUSTOMER),
]

AMENITIES = ["آسانسور", "پارکینگ اختصاصی", "بالکن", "انباری", "نگهبانی", "استخر", "حیاط و باغ", "گرمایش از کف"]

# slug، مالک، عنوان، محله، نوع ملک، نوع معامله، متراژ، قیمت، ودیعه، خواب، حمام، سال ساخت، عکس، منتشرشده، امکانات، بازدید
PROPERTIES = [
    ("niavaran-sunny-apartment", "agent", "آپارتمان نورگیر در نیاوران", "نیاوران", "apartment", "sale", 142,
     18_500_000_000, 0, 3, 2, 1398, "living-room.jpg", True, [0, 1, 2, 4], 124),
    ("darband-garden-villa", "agent", "ویلای باغی در دربند", "دربند", "villa", "sale", 280,
     32_000_000_000, 0, 4, 3, 1395, "garden-villa.jpg", True, [1, 2, 6, 7], 98),
    ("jordan-quiet-apartment", "agent", "آپارتمان آرام در جردن", "جردن", "apartment", "rent", 118,
     85_000_000, 500_000_000, 2, 2, 1400, "bright-interior.jpg", True, [0, 1, 3, 4], 76),
    ("saadat-abad-modern", "agent2", "آپارتمان مدرن در سعادت‌آباد", "سعادت‌آباد", "apartment", "sale", 96,
     9_800_000_000, 0, 2, 1, 1401, "urban-neighborhood.jpg", True, [0, 1, 2], 61),
    ("lavasan-mountain-house", "agent2", "خانه‌ی کوهستانی در لواسان", "لواسان", "house", "sale", 210,
     14_200_000_000, 0, 3, 2, 1392, "mountain-neighborhood.jpg", True, [1, 2, 6], 45),
    ("elahiyeh-rent-apartment", "agent2", "آپارتمان اجاره‌ای در الهیه", "الهیه", "apartment", "rent", 130,
     120_000_000, 800_000_000, 3, 2, 1399, "editorial-home.jpg", True, [0, 1, 2, 3, 4], 87),
    ("velenjak-sunset-home", "agent", "خانه‌ی ویلایی در ولنجک", "ولنجک", "house", "sale", 320,
     41_000_000_000, 0, 4, 4, 1396, "tehran-dusk.jpg", True, [1, 2, 5, 6, 7], 133),
    ("pasdaran-draft-apartment", "agent", "آپارتمان در پاسداران (پیش‌نویس)", "پاسداران", "apartment", "sale", 105,
     11_300_000_000, 0, 2, 2, 1402, "bright-interior.jpg", False, [0, 4], 0),
]

# مختصات نقشه (عرض، طول) هر ملک؛ نمونه‌ها در دو جفت «مشابه» برای نمایش بخش املاک مشابه چیده شده‌اند
COORDINATES = {
    "niavaran-sunny-apartment": (35.8102, 51.4707),
    "darband-garden-villa": (35.8030, 51.4270),
    "jordan-quiet-apartment": (35.7660, 51.4210),
    "saadat-abad-modern": (35.7870, 51.3750),
    "lavasan-mountain-house": (35.8190, 51.6370),
    "elahiyeh-rent-apartment": (35.7920, 51.4150),
    "velenjak-sunset-home": (35.8070, 51.3970),
    "pasdaran-draft-apartment": (35.7790, 51.4540),
}


class Command(BaseCommand):
    help = "ساخت داده‌ی تستی برای توسعه و ارائه."

    def handle(self, *args, **options):
        logger.info("Seeding demo data ...")
        users = self.create_users()
        amenities = [Amenity.objects.get_or_create(name=name)[0] for name in AMENITIES]
        homes = self.create_properties(users, amenities)
        self.create_favorites_and_comparison(users, homes)
        self.create_inquiries(users, homes)
        logger.info("Demo data is ready")
        self.stdout.write(self.style.SUCCESS(
            f"داده‌ی تستی آماده است. کاربران: agent, agent2, customer, customer2, customer3 | رمز همه: {PASSWORD}"
        ))

    def create_users(self):
        users = {}
        for username, email, first, last, phone, role in USERS:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": email, "first_name": first, "last_name": last, "phone_number": phone,
                          "role": role, "is_active": True, "email_verified": True},
            )
            if created:
                user.set_password(PASSWORD)
                user.save(update_fields=("password",))
                logger.info("Demo user created: %s (%s)", username, role)
            users[username] = user
        return users

    def create_properties(self, users, amenities):
        homes = {}
        for (slug, owner, title, hood, ptype, deal, area, price, deposit, beds, baths, year,
             photo, published, amenity_ids, views) in PROPERTIES:
            home, created = Property.objects.get_or_create(
                slug=slug,
                defaults={
                    "owner": users[owner], "title": title, "city": "تهران", "neighborhood": hood,
                    "address": f"{hood}، تهران", "property_type": ptype, "deal_type": deal,
                    "area_sqm": area, "price": price, "deposit": deposit, "bedrooms": beds,
                    "bathrooms": baths, "built_year": year, "is_published": published, "views_count": views,
                    "latitude": COORDINATES[slug][0], "longitude": COORDINATES[slug][1],
                    "description": f"{title}؛ ملکی نورگیر با دسترسی عالی و امکانات کامل در محله‌ی {hood}.",
                },
            )
            if created:
                home.amenities.set([amenities[i] for i in amenity_ids])
                logger.info("Demo property created: %s", slug)
            if not home.images.exists():
                with open(PHOTO_DIR / photo, "rb") as file:
                    PropertyImage.objects.create(property=home, image=File(file, name=photo), alt_text=title)
            homes[slug] = home
        return homes

    def create_favorites_and_comparison(self, users, homes):
        customer, customer2 = users["customer"], users["customer2"]
        default_list, _ = FavoriteList.objects.get_or_create(
            user=customer, name="علاقه‌مندی‌ها", defaults={"is_default": True}
        )
        rent_list, _ = FavoriteList.objects.get_or_create(user=customer, name="برای اجاره")
        Favorite.objects.get_or_create(user=customer, list=default_list, property=homes["niavaran-sunny-apartment"])
        Favorite.objects.get_or_create(user=customer, list=default_list, property=homes["darband-garden-villa"])
        Favorite.objects.get_or_create(user=customer, list=rent_list, property=homes["jordan-quiet-apartment"])

        other_list, _ = FavoriteList.objects.get_or_create(
            user=customer2, name="علاقه‌مندی‌ها", defaults={"is_default": True}
        )
        Favorite.objects.get_or_create(user=customer2, list=other_list, property=homes["saadat-abad-modern"])

        for slug in ("niavaran-sunny-apartment", "darband-garden-villa", "saadat-abad-modern"):
            ComparisonSelection.objects.get_or_create(user=customer, property=homes[slug])

    def create_inquiries(self, users, homes):
        now = timezone.now()
        customer = users["customer"]
        Inquiry.objects.get_or_create(
            property=homes["niavaran-sunny-apartment"], customer=customer,
            defaults={"message": "سلام، آیا امکان بازدید از این آپارتمان در همین هفته وجود دارد؟",
                      "status": Inquiry.Status.NEW},
        )
        answered, created = Inquiry.objects.get_or_create(
            property=homes["jordan-quiet-apartment"], customer=customer,
            defaults={
                "message": "آیا ودیعه‌ی ملک قابل تبدیل به اجاره‌ی بیشتر است؟",
                "status": Inquiry.Status.ANSWERED,
                "agent_response": "سلام، بله؛ با هماهنگی مالک تا ۲۰ درصد قابل تبدیل است. برای بازدید در خدمتم.",
                "responded_at": now - timedelta(hours=5),
                "response_email_sent_at": now - timedelta(hours=5),
            },
        )
        if created:
            InquiryNotification.objects.create(inquiry=answered, channel=InquiryNotification.Channel.EMAIL, sent=True)
            InquiryNotification.objects.create(inquiry=answered, channel=InquiryNotification.Channel.SMS, sent=True)
        Inquiry.objects.get_or_create(
            property=homes["saadat-abad-modern"], customer=users["customer2"],
            defaults={"message": "آیا قیمت قابل مذاکره است؟", "status": Inquiry.Status.IN_PROGRESS},
        )
        Inquiry.objects.get_or_create(
            property=homes["elahiyeh-rent-apartment"], customer=users["customer3"],
            defaults={"message": "آیا نگهداری حیوان خانگی مجاز است؟", "status": Inquiry.Status.CLOSED,
                      "agent_response": "متأسفانه مالک اجازه نمی‌دهد.", "responded_at": now - timedelta(days=2)},
        )

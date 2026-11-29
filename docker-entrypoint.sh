#!/bin/sh
set -e

python manage.py migrate --noinput
# ورود داده‌ی تستی (چندبار اجرا شدن داده‌ی تکراری نمی‌سازد)
python manage.py seed_demo
exec "$@"

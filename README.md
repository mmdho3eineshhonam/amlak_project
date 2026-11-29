# املاک — فاز دوم (روی فاز اول)

| فاز | موارد | محل |
|---|---|---|
| ۱ | تعریف وب اپلیکیشن‌ها، طراحی فرایندها، مدل‌ها | `accounts/ properties/ inquiries/ core/` ، `docs/phase1-report.md` ، `docs/process-diagrams/` ، `docs/er-diagram.png` |
| ۲ | template / url / view ، Formها ، داده‌ی تستی | `core/views.py` `core/urls.py` `core/forms.py` ، `templates/` ، `static/` ، `core/management/commands/seed_demo.py` ، `docs/phase2-report.md` |

گزارش‌ها: [فاز ۱](docs/phase1-report.md) · [فاز ۲](docs/phase2-report.md)

## اجرا

```sh
docker compose up --build
```

- سایت: <http://localhost:8000/>
- ادمین: <http://localhost:8000/admin/> (`docker compose exec web python manage.py createsuperuser`)
- کاربران تستی (رمز همه `amlak-demo-2026`): مشاور `agent` و `agent2` ، مشتری `customer` و `customer2` و `customer3`

بازسازی داده‌ی تستی از صفر: `docker compose down -v` و بعد دوباره `docker compose up --build`.

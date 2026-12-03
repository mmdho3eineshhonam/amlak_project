from django.urls import path

from . import views

urlpatterns = [
    # صفحات عمومی
    path("", views.home, name="home"),
    path("homes/", views.property_list, name="property_list"),
    path("homes/<int:pk>/", views.property_detail, name="property_detail"),
    path("search/forget/", views.forget_last_search, name="forget_last_search"),
    # حساب کاربری
    path("accounts/register/", views.register, name="register"),
    path("accounts/login/", views.LoginView.as_view(), name="login"),
    path("accounts/logout/", views.logout_view, name="logout"),
    # مشتری: استعلام
    path("homes/<int:pk>/inquire/", views.submit_inquiry, name="submit_inquiry"),
    path("my/inquiries/", views.my_inquiries, name="my_inquiries"),
    # مشتری: علاقه‌مندی‌ها
    path("favorites/", views.favorites, name="favorites"),
    path("favorites/lists/new/", views.favorite_list_create, name="favorite_list_create"),
    path("favorites/toggle/<int:pk>/", views.favorite_toggle, name="favorite_toggle"),
    path("favorites/remove/<int:favorite_id>/", views.favorite_remove, name="favorite_remove"),
    # مشتری: مقایسه
    path("compare/", views.compare, name="compare"),
    path("compare/toggle/<int:pk>/", views.compare_toggle, name="compare_toggle"),
    path("compare/clear/", views.compare_clear, name="compare_clear"),
    # مشاور: مدیریت آگهی‌ها
    path("studio/properties/", views.agent_properties, name="agent_properties"),
    path("studio/properties/new/", views.property_create, name="property_create"),
    path("studio/properties/<int:pk>/edit/", views.property_edit, name="property_edit"),
    path("studio/properties/<int:pk>/delete/", views.property_delete, name="property_delete"),
    path("studio/properties/<int:pk>/publish/", views.property_publish_toggle, name="property_publish_toggle"),
    path("studio/properties/<int:pk>/photos/<int:image_id>/delete/", views.property_image_delete, name="property_image_delete"),
    # مشاور: استعلام‌ها
    path("studio/inquiries/", views.agent_inquiries, name="agent_inquiries"),
    path("studio/inquiries/<int:pk>/reply/", views.inquiry_respond, name="inquiry_respond"),
]

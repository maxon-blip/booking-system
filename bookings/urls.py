from django.urls import path

from . import views

app_name = "bookings"

urlpatterns = [
    path("create/", views.booking_create, name="booking_create"),
    path("my/", views.my_bookings, name="my_bookings"),
    path("<int:pk>/edit/", views.booking_edit, name="booking_edit"),
    path("<int:pk>/cancel/", views.booking_cancel, name="booking_cancel"),
    path("<int:pk>/history/", views.booking_history, name="booking_history"),

    path("admin/", views.admin_booking_list, name="admin_booking_list"),
    path("admin/<int:pk>/status/", views.admin_change_status, name="admin_change_status"),
    path("stats/", views.stats, name="stats"),
]
from django.urls import path

from . import views

app_name = "resources"

urlpatterns = [
    path("", views.room_list, name="room_list"),
    path("rooms/<int:pk>/", views.room_detail, name="room_detail"),
    path("equipment/", views.equipment_list, name="equipment_list"),

    path("manage/rooms/new/", views.room_create, name="room_create"),
    path("manage/rooms/<int:pk>/edit/", views.room_update, name="room_update"),
    path("manage/rooms/<int:pk>/toggle/", views.room_toggle, name="room_toggle"),

    path("manage/equipment/new/", views.equipment_create, name="equipment_create"),
    path("manage/equipment/<int:pk>/edit/", views.equipment_update, name="equipment_update"),
    path("manage/equipment/<int:pk>/toggle/", views.equipment_toggle, name="equipment_toggle"),
]
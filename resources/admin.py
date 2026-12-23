from django.contrib import admin

from .models import Equipment, Room


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("name", "room_type", "capacity", "location", "is_active")
    list_filter = ("room_type", "is_active")
    search_fields = ("name", "location")


@admin.register(Equipment)
class EquipmentAdmin(admin.ModelAdmin):
    list_display = ("name", "inventory_number", "category", "condition", "room", "is_active")
    list_filter = ("category", "condition", "is_active")
    search_fields = ("name", "inventory_number")
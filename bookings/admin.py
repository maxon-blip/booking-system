from django.contrib import admin

from .models import Booking, BookingHistory


@admin.register(Booking)
class BookingAdmin(admin.ModelAdmin):
    list_display = ("id", "resource_display", "created_by", "responsible_user", "start_at", "end_at", "status")
    list_filter = ("status", "start_at")
    search_fields = ("created_by__username", "responsible_user__username", "room__name", "equipment__name", "purpose")

    @admin.display(description="Ресурс")
    def resource_display(self, obj):
        return obj.resource_label()


@admin.register(BookingHistory)
class BookingHistoryAdmin(admin.ModelAdmin):
    list_display = ("booking", "changed_by", "action", "old_status", "new_status", "created_at")
    list_filter = ("action",)
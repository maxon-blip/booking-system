from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Q

from resources.models import Equipment, Room


class Booking(models.Model):
    class Status(models.TextChoices):
        ACTIVE = "ACTIVE", "Активно"
        CANCELLED = "CANCELLED", "Отменено"
        COMPLETED = "COMPLETED", "Завершено"

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="created_bookings",
        verbose_name="Создатель",
    )
    responsible_user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="responsible_bookings",
        verbose_name="Ответственный",
    )
    room = models.ForeignKey(
        Room, on_delete=models.PROTECT, null=True, blank=True,
        related_name="bookings", verbose_name="Аудитория",
    )
    equipment = models.ForeignKey(
        Equipment, on_delete=models.PROTECT, null=True, blank=True,
        related_name="bookings", verbose_name="Оборудование",
    )
    start_at = models.DateTimeField("Начало")
    end_at = models.DateTimeField("Окончание")
    status = models.CharField("Статус", max_length=15, choices=Status.choices, default=Status.ACTIVE)
    purpose = models.CharField("Цель", max_length=255, blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ("-start_at", "-id")
        verbose_name = "бронирование"
        verbose_name_plural = "Бронирования"
        constraints = [
            models.CheckConstraint(
                condition=Q(end_at__gt=F("start_at")),
                name="booking_end_after_start",
            ),
            models.CheckConstraint(
                condition=(
                    (Q(room__isnull=False) & Q(equipment__isnull=True))
                    | (Q(room__isnull=True) & Q(equipment__isnull=False))
                ),
                name="booking_exactly_one_resource",
            ),
        ]

    def resource(self):
        return self.room or self.equipment

    def resource_label(self):
        return str(self.room) if self.room else str(self.equipment)

    def clean(self):
        super().clean()
        if bool(self.room) == bool(self.equipment):
            raise ValidationError("Выберите ровно один ресурс: аудиторию ИЛИ оборудование.")
        if self.start_at and self.end_at and self.end_at <= self.start_at:
            raise ValidationError({"end_at": "Время окончания должно быть позже начала."})

    def __str__(self):
        return f"{self.resource_label()} — {self.start_at:%d.%m.%Y %H:%M} ({self.get_status_display()})"


class BookingHistory(models.Model):
    class Action(models.TextChoices):
        CREATED = "CREATED", "Создано"
        UPDATED = "UPDATED", "Изменено"
        CANCELLED = "CANCELLED", "Отменено"
        STATUS_CHANGED = "STATUS_CHANGED", "Статус изменён"

    booking = models.ForeignKey(
        Booking, on_delete=models.CASCADE, related_name="history", verbose_name="Бронирование",
    )
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.PROTECT, verbose_name="Кто изменил",
    )
    action = models.CharField("Действие", max_length=20, choices=Action.choices)
    old_status = models.CharField("Бывший статус", max_length=15, blank=True, null=True)
    new_status = models.CharField("Новый статус", max_length=15, blank=True, null=True)
    old_start_at = models.DateTimeField("Былое начало", null=True, blank=True)
    new_start_at = models.DateTimeField("Новое начало", null=True, blank=True)
    old_end_at = models.DateTimeField("Былое окончание", null=True, blank=True)
    new_end_at = models.DateTimeField("Новое окончание", null=True, blank=True)
    comment = models.TextField("Комментарий", blank=True)
    created_at = models.DateTimeField("Дата записи", auto_now_add=True)

    class Meta:
        ordering = ("-created_at", "-id")
        verbose_name = "запись истории"
        verbose_name_plural = "История изменений"

    def __str__(self):
        return f"{self.booking_id}: {self.get_action_display()} ({self.created_at:%d.%m.%Y %H:%M})"
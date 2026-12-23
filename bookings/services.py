from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from .models import Booking, BookingHistory


def can_manage_booking(user, booking):
    """Своё бронирование редактирует владелец (создатель) или администратор."""
    return user.is_authenticated and (user.is_admin_role or booking.created_by_id == user.id)


def check_booking_available(*, room=None, equipment=None, start_at, end_at, exclude_pk=None):
    """Проверка доступности ресурса и отсутствия пересечений — выполняется на сервере."""
    if bool(room) == bool(equipment):
        raise ValidationError("Выберите ровно один ресурс: аудиторию ИЛИ оборудование.")

    resource = room or equipment
    if not resource.is_active:
        raise ValidationError("Выбранный ресурс недоступен для бронирования.")

    if start_at >= end_at:
        raise ValidationError("Время окончания должно быть позже времени начала.")

    if end_at <= timezone.now():
        raise ValidationError("Нельзя бронировать прошедший интервал.")

    qs = Booking.objects.filter(
        status=Booking.Status.ACTIVE,
        start_at__lt=end_at,
        end_at__gt=start_at,
    )
    if room is not None:
        qs = qs.filter(room=room)
    else:
        qs = qs.filter(equipment=equipment)
    if exclude_pk is not None:
        qs = qs.exclude(pk=exclude_pk)

    conflict = qs.first()
    if conflict:
        raise ValidationError(
            f"Ресурс «{resource}» уже занят с {conflict.start_at:%d.%m.%Y %H:%M} "
            f"до {conflict.end_at:%d.%m.%Y %H:%M}. Выберите другой интервал."
        )


@transaction.atomic
def create_booking(*, user, room=None, equipment=None, start_at, end_at,
                   responsible_user=None, purpose=""):
    check_booking_available(room=room, equipment=equipment, start_at=start_at, end_at=end_at)
    booking = Booking.objects.create(
        created_by=user,
        responsible_user=responsible_user or user,
        room=room,
        equipment=equipment,
        start_at=start_at,
        end_at=end_at,
        purpose=purpose,
        status=Booking.Status.ACTIVE,
    )
    BookingHistory.objects.create(
        booking=booking,
        changed_by=user,
        action=BookingHistory.Action.CREATED,
        new_status=booking.status,
        new_start_at=booking.start_at,
        new_end_at=booking.end_at,
        comment="Заявка создана",
    )
    return booking


@transaction.atomic
def update_booking(*, booking, user, room=None, equipment=None, start_at, end_at,
                   responsible_user=None, purpose=""):
    if not can_manage_booking(user, booking):
        raise PermissionDenied("Нельзя изменять бронирование другого пользователя.")
    if booking.status != Booking.Status.ACTIVE:
        raise ValidationError("Можно изменять только активное бронирование.")

    check_booking_available(
        room=room, equipment=equipment, start_at=start_at, end_at=end_at,
        exclude_pk=booking.pk,
    )
    old_status, old_start, old_end = booking.status, booking.start_at, booking.end_at
    booking.room = room
    booking.equipment = equipment
    booking.start_at = start_at
    booking.end_at = end_at
    booking.responsible_user = responsible_user or booking.responsible_user
    booking.purpose = purpose
    booking.save()

    BookingHistory.objects.create(
        booking=booking,
        changed_by=user,
        action=BookingHistory.Action.UPDATED,
        old_status=old_status,
        new_status=booking.status,
        old_start_at=old_start,
        new_start_at=booking.start_at,
        old_end_at=old_end,
        new_end_at=booking.end_at,
        comment="Изменены ресурс/интервал, доступность проверена повторно",
    )
    return booking


@transaction.atomic
def cancel_booking(*, booking, user):
    if not can_manage_booking(user, booking):
        raise PermissionDenied("Нельзя отменять бронирование другого пользователя.")
    if booking.status == Booking.Status.CANCELLED:
        return booking

    old_status = booking.status
    booking.status = Booking.Status.CANCELLED
    booking.save(update_fields=["status", "updated_at"])
    BookingHistory.objects.create(
        booking=booking,
        changed_by=user,
        action=BookingHistory.Action.CANCELLED,
        old_status=old_status,
        new_status=booking.status,
        comment="Бронирование отменено, ресурс освобождён",
    )
    return booking


@transaction.atomic
def change_status(*, booking, user, new_status):
    """Только администратор. При возврате в ACTIVE доступность проверяется заново."""
    if not user.is_admin_role:
        raise PermissionDenied("Изменять статус может только администратор.")
    if new_status == booking.status:
        return booking
    if new_status == Booking.Status.ACTIVE:
        check_booking_available(
            room=booking.room,
            equipment=booking.equipment,
            start_at=booking.start_at,
            end_at=booking.end_at,
            exclude_pk=booking.pk,
        )
    old_status = booking.status
    booking.status = new_status
    booking.save(update_fields=["status", "updated_at"])
    BookingHistory.objects.create(
        booking=booking,
        changed_by=user,
        action=BookingHistory.Action.STATUS_CHANGED,
        old_status=old_status,
        new_status=new_status,
        comment="Статус изменён администратором",
    )
    return booking
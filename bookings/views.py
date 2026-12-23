from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from .forms import BookingForm
from .models import Booking
from .services import (
    can_manage_booking,
    cancel_booking,
    change_status,
    create_booking,
    update_booking,
)


def _default_interval():
    now = timezone.localtime(timezone.now())
    start = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    end = start + timedelta(hours=2)
    return start.strftime("%Y-%m-%dT%H:%M"), end.strftime("%Y-%m-%dT%H:%M")


@login_required
def booking_create(request):
    start_default, end_default = _default_interval()

    if request.method == "POST":
        form = BookingForm(request.POST)
        if form.is_valid():
            try:
                create_booking(
                    user=request.user,
                    room=form.cleaned_data.get("room"),
                    equipment=form.cleaned_data.get("equipment"),
                    start_at=form.cleaned_data["start_at"],
                    end_at=form.cleaned_data["end_at"],
                    responsible_user=form.cleaned_data.get("responsible_user"),
                    purpose=form.cleaned_data.get("purpose", ""),
                )
            except ValidationError as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, "Бронирование успешно создано.")
                return redirect("bookings:my_bookings")
    else:
        initial = {
            "start_at": request.GET.get("start_at") or start_default,
            "end_at": request.GET.get("end_at") or end_default,
            "responsible_user": request.user,
        }
        if request.GET.get("room", "").isdigit():
            initial["room"] = request.GET.get("room")
        if request.GET.get("equipment", "").isdigit():
            initial["equipment"] = request.GET.get("equipment")
        form = BookingForm(initial=initial)

    return render(request, "bookings/booking_form.html", {"form": form, "title": "Новое бронирование"})


@login_required
def my_bookings(request):
    qs = (
        Booking.objects.filter(created_by=request.user)
        .select_related("room", "equipment", "created_by", "responsible_user")
        .prefetch_related("history")
    )
    status = request.GET.get("status", "").strip()
    if status in Booking.Status.values:
        qs = qs.filter(status=status)

    return render(
        request,
        "bookings/my_bookings.html",
        {"bookings": qs, "status": status, "statuses": Booking.Status.choices},
    )


@login_required
def booking_edit(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not can_manage_booking(request.user, booking):
        raise PermissionDenied("Нельзя изменять бронирование другого пользователя.")
    if booking.status != Booking.Status.ACTIVE:
        messages.error(request, "Изменять можно только активное бронирование.")
        return redirect("bookings:my_bookings")

    if request.method == "POST":
        # Без instance=: объект booking в памяти не портится до вызова сервиса
        form = BookingForm(request.POST)
        if form.is_valid():
            try:
                update_booking(
                    booking=booking,
                    user=request.user,
                    room=form.cleaned_data.get("room"),
                    equipment=form.cleaned_data.get("equipment"),
                    start_at=form.cleaned_data["start_at"],
                    end_at=form.cleaned_data["end_at"],
                    responsible_user=form.cleaned_data.get("responsible_user"),
                    purpose=form.cleaned_data.get("purpose", ""),
                )
            except (ValidationError, PermissionDenied) as exc:
                form.add_error(None, exc)
            else:
                messages.success(request, "Бронирование обновлено, доступность проверена повторно.")
                return redirect("bookings:my_bookings")
    else:
        form = BookingForm(
            initial={
                "room": booking.room_id,
                "equipment": booking.equipment_id,
                "start_at": timezone.localtime(booking.start_at).strftime("%Y-%m-%dT%H:%M"),
                "end_at": timezone.localtime(booking.end_at).strftime("%Y-%m-%dT%H:%M"),
                "responsible_user": booking.responsible_user_id,
                "purpose": booking.purpose,
            }
        )

    return render(
        request,
        "bookings/booking_form.html",
        {"form": form, "title": f"Изменение бронирования №{booking.pk}", "booking": booking},
    )


@login_required
def booking_cancel(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not can_manage_booking(request.user, booking):
        raise PermissionDenied("Нельзя отменять бронирование другого пользователя.")

    if request.method == "POST":
        cancel_booking(booking=booking, user=request.user)
        messages.success(request, "Бронирование отменено, ресурс освобождён.")
        return redirect("bookings:my_bookings")

    return render(request, "bookings/booking_cancel.html", {"booking": booking})


@login_required
def booking_history(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    if not can_manage_booking(request.user, booking):
        raise PermissionDenied("История доступна только владельцу или администратору.")

    return render(
        request,
        "bookings/booking_history.html",
        {"booking": booking, "records": booking.history.select_related("changed_by")},
    )


@admin_required
def admin_booking_list(request):
    qs = Booking.objects.select_related(
        "room", "equipment", "created_by", "responsible_user"
    )
    status = request.GET.get("status", "").strip()
    room_id = request.GET.get("room", "").strip()
    q = request.GET.get("q", "").strip()

    if status in Booking.Status.values:
        qs = qs.filter(status=status)
    if room_id.isdigit():
        qs = qs.filter(room_id=int(room_id))
    if q:
        qs = qs.filter(
            Q(created_by__username__icontains=q)
            | Q(responsible_user__username__icontains=q)
            | Q(room__name__icontains=q)
            | Q(equipment__name__icontains=q)
            | Q(purpose__icontains=q)
        )

    return render(
        request,
        "bookings/admin_booking_list.html",
        {
            "bookings": qs,
            "status": status,
            "room_id": room_id,
            "q": q,
            "statuses": Booking.Status.choices,
        },
    )


@require_POST
@admin_required
def admin_change_status(request, pk):
    booking = get_object_or_404(Booking, pk=pk)
    new_status = request.POST.get("status", "")
    if new_status not in Booking.Status.values:
        messages.error(request, "Неизвестный статус.")
    else:
        try:
            change_status(booking=booking, user=request.user, new_status=new_status)
        except ValidationError as exc:
            messages.error(request, "; ".join(exc.messages))
        else:
            messages.success(request, f"Статус бронирования №{booking.pk} изменён.")
    return redirect("bookings:admin_booking_list")


@admin_required
def stats(request):
    today = timezone.localdate()
    date_from_raw = request.GET.get("date_from", (today - timedelta(days=30)).isoformat())
    date_to_raw = request.GET.get("date_to", today.isoformat())
    try:
        date_from = date.fromisoformat(date_from_raw)
        date_to = date.fromisoformat(date_to_raw)
    except ValueError:
        messages.error(request, "Неверный формат даты.")
        date_from, date_to = today - timedelta(days=30), today
    if date_from > date_to:
        date_from, date_to = date_to, date_from

    qs = Booking.objects.filter(start_at__date__range=(date_from, date_to))
    total = qs.count()
    cancelled = qs.filter(status=Booking.Status.CANCELLED).count()
    cancel_share = round(cancelled / total * 100, 1) if total else 0

    by_room = (
        qs.filter(room__isnull=False)
        .values("room__name")
        .annotate(
            total=Count("id"),
            cancelled=Count("id", filter=Q(status=Booking.Status.CANCELLED)),
        )
        .order_by("-total", "room__name")
    )
    for row in by_room:
        row["cancel_share"] = round(row["cancelled"] / row["total"] * 100, 1) if row["total"] else 0

    return render(
        request,
        "bookings/stats.html",
        {
            "date_from": date_from.isoformat(),
            "date_to": date_to.isoformat(),
            "total": total,
            "cancelled": cancelled,
            "cancel_share": cancel_share,
            "by_room": by_room,
        },
    )
from datetime import date, datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from django.views.decorators.http import require_POST

from accounts.decorators import admin_required
from bookings.models import Booking
from .forms import EquipmentForm, RoomForm
from .models import Equipment, Room


def _parse_dt(value):
    """Преобразует строку из datetime-local ('YYYY-MM-DDTHH:MM') в aware datetime."""
    if not value:
        return None
    dt = parse_datetime(value.strip())
    if dt is None:
        return None
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    return dt


def _busy_room_ids(start_at, end_at):
    return Booking.objects.filter(
        status=Booking.Status.ACTIVE,
        room__isnull=False,
        start_at__lt=end_at,
        end_at__gt=start_at,
    ).values_list("room_id", flat=True)


def _busy_equipment_ids(start_at, end_at):
    return Booking.objects.filter(
        status=Booking.Status.ACTIVE,
        equipment__isnull=False,
        start_at__lt=end_at,
        end_at__gt=start_at,
    ).values_list("equipment_id", flat=True)


@login_required
def room_list(request):
    qs = Room.objects.all()
    if not request.user.is_admin_role:
        qs = qs.filter(is_active=True)

    q = request.GET.get("q", "").strip()
    room_type = request.GET.get("room_type", "").strip()
    min_capacity = request.GET.get("min_capacity", "").strip()
    equipment_q = request.GET.get("equipment", "").strip()
    start_raw = request.GET.get("start_at", "")
    end_raw = request.GET.get("end_at", "")
    only_free = request.GET.get("free") == "1"

    start_dt = _parse_dt(start_raw)
    end_dt = _parse_dt(end_raw)

    if q:
        qs = qs.filter(
            Q(name__icontains=q) | Q(location__icontains=q) | Q(description__icontains=q)
        )
    if room_type in Room.RoomType.values:
        qs = qs.filter(room_type=room_type)
    if min_capacity:
        try:
            qs = qs.filter(capacity__gte=int(min_capacity))
        except ValueError:
            messages.error(request, "Вместимость должна быть целым числом.")
    if equipment_q:
        qs = qs.filter(
            equipment__name__icontains=equipment_q,
            equipment__is_active=True,
        ).distinct()

    if start_dt and end_dt:
        if end_dt <= start_dt:
            messages.error(request, "Окончание интервала должно быть позже начала.")
        else:
            qs = qs.exclude(pk__in=_busy_room_ids(start_dt, end_dt))
    elif only_free:
        now = timezone.now()
        qs = qs.exclude(pk__in=_busy_room_ids(now, now + timedelta(hours=2)))

    return render(
        request,
        "resources/room_list.html",
        {
            "rooms": qs.prefetch_related("equipment"),
            "q": q,
            "room_type": room_type,
            "min_capacity": min_capacity,
            "equipment_q": equipment_q,
            "start_at": start_raw,
            "end_at": end_raw,
            "only_free": only_free,
            "room_types": Room.RoomType.choices,
        },
    )


@login_required
def room_detail(request, pk):
    room = get_object_or_404(Room, pk=pk)
    if not room.is_active and not request.user.is_admin_role:
        raise PermissionDenied("Аудитория недоступна.")

    day_raw = request.GET.get("date")
    try:
        selected_date = date.fromisoformat(day_raw) if day_raw else timezone.localdate()
    except ValueError:
        selected_date = timezone.localdate()
        messages.error(request, "Неверный формат даты, показана сегодняшняя дата.")

    day_start = timezone.make_aware(datetime.combine(selected_date, time.min))
    day_end = timezone.make_aware(datetime.combine(selected_date, time.max))

    schedule = (
        room.bookings.filter(status=Booking.Status.ACTIVE, start_at__lt=day_end, end_at__gt=day_start)
        .select_related("created_by", "responsible_user")
        .order_by("start_at")
    )

    return render(
        request,
        "resources/room_detail.html",
        {
            "room": room,
            "equipment_list": room.equipment.all(),
            "schedule": schedule,
            "selected_date": selected_date.isoformat(),
            "prev_date": (selected_date - timedelta(days=1)).isoformat(),
            "next_date": (selected_date + timedelta(days=1)).isoformat(),
        },
    )


@login_required
def equipment_list(request):
    qs = Equipment.objects.select_related("room")
    if not request.user.is_admin_role:
        qs = qs.filter(is_active=True)

    q = request.GET.get("q", "").strip()
    category = request.GET.get("category", "").strip()
    condition = request.GET.get("condition", "").strip()
    room_id = request.GET.get("room", "").strip()
    start_dt = _parse_dt(request.GET.get("start_at"))
    end_dt = _parse_dt(request.GET.get("end_at"))

    if q:
        qs = qs.filter(Q(name__icontains=q) | Q(inventory_number__icontains=q))
    if category in Equipment.Category.values:
        qs = qs.filter(category=category)
    if condition in Equipment.Condition.values:
        qs = qs.filter(condition=condition)
    if room_id.isdigit():
        qs = qs.filter(room_id=int(room_id))
    if start_dt and end_dt and end_dt > start_dt:
        qs = qs.exclude(pk__in=_busy_equipment_ids(start_dt, end_dt))

    return render(
        request,
        "resources/equipment_list.html",
        {
            "equipment_list": qs,
            "q": q,
            "category": category,
            "condition": condition,
            "room_id": room_id,
            "start_at": request.GET.get("start_at", ""),
            "end_at": request.GET.get("end_at", ""),
            "categories": Equipment.Category.choices,
            "conditions": Equipment.Condition.choices,
            "rooms": Room.objects.filter(is_active=True),
        },
    )


@admin_required
def room_create(request):
    if request.method == "POST":
        form = RoomForm(request.POST)
        if form.is_valid():
            room = form.save()
            messages.success(request, f"Аудитория «{room.name}» добавлена.")
            return redirect("resources:room_detail", pk=room.pk)
    else:
        form = RoomForm()

    return render(
        request,
        "resources/resource_form.html",
        {"form": form, "title": "Новая аудитория", "back_url": reverse("resources:room_list")},
    )


@admin_required
def room_update(request, pk):
    room = get_object_or_404(Room, pk=pk)
    if request.method == "POST":
        form = RoomForm(request.POST, instance=room)
        if form.is_valid():
            form.save()
            messages.success(request, f"Аудитория «{room.name}» обновлена.")
            return redirect("resources:room_detail", pk=room.pk)
    else:
        form = RoomForm(instance=room)

    return render(
        request,
        "resources/resource_form.html",
        {"form": form, "title": f"Редактирование: {room.name}", "back_url": reverse("resources:room_list")},
    )


@require_POST
@admin_required
def room_toggle(request, pk):
    room = get_object_or_404(Room, pk=pk)
    room.is_active = not room.is_active
    room.save(update_fields=["is_active", "updated_at"])
    status = "доступна" if room.is_active else "скрыта"
    messages.success(request, f"Аудитория «{room.name}» теперь {status}.")
    return redirect("resources:room_list")


@admin_required
def equipment_create(request):
    if request.method == "POST":
        form = EquipmentForm(request.POST)
        if form.is_valid():
            item = form.save()
            messages.success(request, f"Оборудование «{item.name}» добавлено.")
            return redirect("resources:equipment_list")
    else:
        form = EquipmentForm()

    return render(
        request,
        "resources/resource_form.html",
        {"form": form, "title": "Новое оборудование", "back_url": reverse("resources:equipment_list")},
    )


@admin_required
def equipment_update(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    if request.method == "POST":
        form = EquipmentForm(request.POST, instance=item)
        if form.is_valid():
            form.save()
            messages.success(request, f"Оборудование «{item.name}» обновлено.")
            return redirect("resources:equipment_list")
    else:
        form = EquipmentForm(instance=item)

    return render(
        request,
        "resources/resource_form.html",
        {"form": form, "title": f"Редактирование: {item.name}", "back_url": reverse("resources:equipment_list")},
    )


@require_POST
@admin_required
def equipment_toggle(request, pk):
    item = get_object_or_404(Equipment, pk=pk)
    item.is_active = not item.is_active
    item.save(update_fields=["is_active", "updated_at"])
    status = "доступно" if item.is_active else "скрыто"
    messages.success(request, f"Оборудование «{item.name}» теперь {status}.")
    return redirect("resources:equipment_list")
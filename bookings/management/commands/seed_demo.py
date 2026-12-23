from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from bookings.models import Booking, BookingHistory
from resources.models import Equipment, Room

User = get_user_model()


class Command(BaseCommand):
    help = "Заполняет базу тестовыми аккаунтами, аудиториями, оборудованием и бронированиями"

    @transaction.atomic
    def handle(self, *args, **options):
        accounts = [
            ("admin", "Admin12345!", "Иванова Анна Сергеевна", "admin@example.edu", User.Role.ADMIN, True),
            ("user", "User12345!", "Петров Иван Иванович", "user@example.edu", User.Role.USER, False),
            ("teacher", "Teacher12345!", "Смирнова Елена Викторовна", "teacher@example.edu", User.Role.USER, False),
        ]
        users = {}
        for username, password, full_name, email, role, is_super in accounts:
            user, _ = User.objects.get_or_create(
                username=username,
                defaults={
                    "full_name": full_name, "email": email,
                    "role": role, "is_staff": is_super, "is_superuser": is_super,
                },
            )
            user.role = role
            user.is_staff = is_super
            user.is_superuser = is_super
            user.full_name = full_name
            user.set_password(password)
            user.save()
            users[username] = user

        rooms_data = [
            ("А-101", Room.RoomType.SEMINAR, 30, "Корпус 1, этаж 1", "Учебная аудитория для семинаров"),
            ("А-205", Room.RoomType.LECTURE, 80, "Корпус 1, этаж 2", "Лекционная с проектором"),
            ("Б-310", Room.RoomType.COMPUTER, 24, "Корпус 2, этаж 3", "Компьютерный класс"),
            ("Б-402", Room.RoomType.LAB, 20, "Корпус 2, этаж 4", "Лаборатория физики"),
            ("В-100", Room.RoomType.CONFERENCE, 40, "Корпус 3, этаж 1", "Конференц-зал"),
        ]
        rooms = {}
        for name, rtype, capacity, location, desc in rooms_data:
            room, _ = Room.objects.get_or_create(
                name=name,
                defaults={
                    "room_type": rtype, "capacity": capacity,
                    "location": location, "description": desc,
                },
            )
            rooms[name] = room

        equip_data = [
            ("INV-0001", "Проектор Epson EB-X500", Equipment.Category.PROJECTOR, Equipment.Condition.OK, "А-205"),
            ("INV-0002", "Проектор BenQ MH560", Equipment.Category.PROJECTOR, Equipment.Condition.OK, "А-101"),
            ("INV-0003", "Компьютер Dell OptiPlex", Equipment.Category.COMPUTER, Equipment.Condition.OK, "Б-310"),
            ("INV-0004", "Аудиосистема Bose", Equipment.Category.AUDIO, Equipment.Condition.NEEDS_REPAIR, "В-100"),
            ("INV-0005", "Микрофон беспроводной", Equipment.Category.AUDIO, Equipment.Condition.OK, None),
            ("INV-0006", "Ноутбук Lenovo ThinkPad", Equipment.Category.COMPUTER, Equipment.Condition.OK, None),
        ]
        for inv, name, cat, cond, room_name in equip_data:
            Equipment.objects.get_or_create(
                inventory_number=inv,
                defaults={
                    "name": name, "category": cat, "condition": cond,
                    "room": rooms[room_name] if room_name else None,
                },
            )

        now = timezone.localtime(timezone.now())
        base = (now + timedelta(days=1)).replace(hour=10, minute=0, second=0, microsecond=0)
        past = (now - timedelta(days=6)).replace(hour=12, minute=0, second=0, microsecond=0)

        samples = [
            (rooms["А-101"], users["user"], base, base + timedelta(hours=2),
             Booking.Status.ACTIVE, "Семинар по математике"),
            (rooms["А-101"], users["teacher"], base + timedelta(hours=3), base + timedelta(hours=4),
             Booking.Status.ACTIVE, "Консультация"),
            (rooms["А-205"], users["teacher"], base, base + timedelta(hours=2),
             Booking.Status.ACTIVE, "Лекция по истории"),
            (rooms["Б-310"], users["user"], base, base + timedelta(hours=2),
             Booking.Status.CANCELLED, "Практикум (отменён)"),
            (rooms["В-100"], users["admin"], base + timedelta(days=1), base + timedelta(days=1, hours=3),
             Booking.Status.ACTIVE, "Совещание кафедры"),
            (rooms["А-205"], users["user"], past, past + timedelta(hours=2),
             Booking.Status.CANCELLED, "Отменённая лекция"),
            (Equipment.objects.get(inventory_number="INV-0005"), users["teacher"],
             base + timedelta(hours=5), base + timedelta(hours=7),
             Booking.Status.ACTIVE, "Выездной семинар"),
        ]

        created_count = 0
        for resource, owner, start_at, end_at, status, purpose in samples:
            is_room = isinstance(resource, Room)
            booking, created = Booking.objects.get_or_create(
                room=resource if is_room else None,
                equipment=None if is_room else resource,
                start_at=start_at,
                purpose=purpose,
                defaults={
                    "end_at": end_at, "status": status,
                    "created_by": owner, "responsible_user": owner,
                },
            )
            if not created:
                continue
            created_count += 1
            BookingHistory.objects.create(
                booking=booking,
                changed_by=owner,
                action=BookingHistory.Action.CREATED,
                new_status=Booking.Status.ACTIVE,
                new_start_at=start_at,
                new_end_at=end_at,
                comment="Заявка создана (тестовые данные)",
            )
            if status == Booking.Status.CANCELLED:
                BookingHistory.objects.create(
                    booking=booking,
                    changed_by=owner,
                    action=BookingHistory.Action.CANCELLED,
                    old_status=Booking.Status.ACTIVE,
                    new_status=Booking.Status.CANCELLED,
                    comment="Бронирование отменено (тестовые данные)",
                )

        self.stdout.write(self.style.SUCCESS(
            f"Готово: 3 аккаунта, {len(rooms)} аудиторий, 6 единиц оборудования, "
            f"новых бронирований: {created_count}"
        ))
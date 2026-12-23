from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from bookings.models import Booking, BookingHistory
from resources.models import Room

User = get_user_model()


class BookingFlowTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username="admin", password="Admin12345!",
            role=User.Role.ADMIN, is_staff=True, is_superuser=True,
        )
        self.user1 = User.objects.create_user(username="u1", password="User12345!", full_name="Иван Петров")
        self.user2 = User.objects.create_user(username="u2", password="User12345!", full_name="Олег Сидоров")
        self.room = Room.objects.create(name="Т-100", capacity=30, location="Корпус 1")
        now = timezone.localtime(timezone.now())
        self.start = (now + timedelta(days=2)).replace(hour=10, minute=0, second=0, microsecond=0)
        self.end = self.start + timedelta(hours=2)
        self.client.force_login(self.user1)

    def _dt(self, dt):
        return dt.strftime("%Y-%m-%dT%H:%M")

    def _post_booking(self, start=None, end=None, room=None, **extra):
        data = {
            "room": room or self.room.pk,
            "start_at": self._dt(start or self.start),
            "end_at": self._dt(end or self.end),
            "responsible_user": self.user1.pk,
            "purpose": "Тестовая заявка",
        }
        data.update(extra)
        return self.client.post(reverse("bookings:booking_create"), data)

    def test_01_registration_password_hash_and_login(self):
        self.client.logout()
        resp = self.client.post(reverse("accounts:register"), {
            "username": "newuser", "full_name": "Новый Пользователь",
            "password1": "StrongPass123!", "password2": "StrongPass123!",
        })
        self.assertEqual(resp.status_code, 302)
        new_user = User.objects.get(username="newuser")
        self.assertNotEqual(new_user.password, "StrongPass123!")
        self.assertTrue(new_user.check_password("StrongPass123!"))
        self.assertEqual(new_user.role, User.Role.USER)
        self.assertTrue(self.client.login(username="newuser", password="StrongPass123!"))

    def test_02_create_booking_and_persist_after_relogin(self):
        resp = self._post_booking()
        self.assertEqual(resp.status_code, 302)
        booking = Booking.objects.get()
        self.assertEqual(booking.status, Booking.Status.ACTIVE)
        self.assertEqual(booking.created_by, self.user1)
        self.assertTrue(booking.history.filter(action=BookingHistory.Action.CREATED).exists())
        self.client.logout()
        self.client.force_login(self.user1)
        self.assertContains(self.client.get(reverse("bookings:my_bookings")), "Т-100")

    def test_03_overlapping_booking_rejected_on_server(self):
        self._post_booking()
        resp = self._post_booking(
            start=self.start + timedelta(hours=1),
            end=self.end + timedelta(hours=1),
        )
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        self.assertEqual(Booking.objects.count(), 1)
        # Смежный интервал (начало = конец первой заявки) разрешён
        resp2 = self._post_booking(start=self.end, end=self.end + timedelta(hours=1))
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(Booking.objects.count(), 2)

    def test_04_cancel_frees_resource(self):
        self._post_booking()
        booking = Booking.objects.get()
        resp = self.client.post(reverse("bookings:booking_cancel", args=[booking.pk]))
        self.assertEqual(resp.status_code, 302)
        booking.refresh_from_db()
        self.assertEqual(booking.status, Booking.Status.CANCELLED)
        self.assertTrue(booking.history.filter(action=BookingHistory.Action.CANCELLED).exists())
        resp2 = self._post_booking()
        self.assertEqual(resp2.status_code, 302)
        self.assertEqual(Booking.objects.filter(status=Booking.Status.ACTIVE).count(), 1)

    def test_05_edit_rechecks_availability(self):
        self._post_booking()
        b1 = Booking.objects.get()
        self._post_booking(start=self.end, end=self.end + timedelta(hours=2))
        # Попытка перенести на пересекающееся время
        resp = self.client.post(reverse("bookings:booking_edit", args=[b1.pk]), {
            "room": self.room.pk,
            "start_at": self._dt(self.end - timedelta(hours=1)),
            "end_at": self._dt(self.end + timedelta(hours=1)),
            "responsible_user": self.user1.pk,
            "purpose": "Перенос на занятое время",
        })
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        b1.refresh_from_db()
        self.assertEqual(b1.start_at, self.start)
        # Перенос на свободное время
        resp2 = self.client.post(reverse("bookings:booking_edit", args=[b1.pk]), {
            "room": self.room.pk,
            "start_at": self._dt(self.end + timedelta(hours=2)),
            "end_at": self._dt(self.end + timedelta(hours=3)),
            "responsible_user": self.user1.pk,
            "purpose": "Перенос",
        })
        self.assertEqual(resp2.status_code, 302)
        self.assertTrue(b1.history.filter(action=BookingHistory.Action.UPDATED).exists())

    def test_06_permissions(self):
        self._post_booking()
        booking = Booking.objects.get()
        self.client.force_login(self.user2)
        self.assertEqual(self.client.get(reverse("bookings:booking_edit", args=[booking.pk])).status_code, 403)
        self.assertEqual(self.client.post(reverse("bookings:booking_cancel", args=[booking.pk])).status_code, 403)
        self.assertEqual(self.client.get(reverse("resources:room_create")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("bookings:my_bookings")), "Тестовая заявка")

    def test_07_invalid_dates_and_empty_fields(self):
        resp = self.client.post(reverse("bookings:booking_create"), {"room": self.room.pk})
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.context["form"].errors)
        resp2 = self._post_booking(start=self.end, end=self.start)
        self.assertEqual(resp2.status_code, 200)
        self.assertTrue(resp2.context["form"].errors)
        self.assertEqual(Booking.objects.count(), 0)

    def test_08_admin_adds_room_and_stats(self):
        self._post_booking()
        self.client.force_login(self.admin)
        resp = self.client.post(reverse("resources:room_create"), {
            "name": "Н-777", "room_type": Room.RoomType.LAB,
            "capacity": "25", "location": "Корпус 9", "is_active": "on",
        })
        self.assertEqual(resp.status_code, 302)
        self.client.force_login(self.user1)
        self.assertContains(self.client.get(reverse("resources:room_list")), "Н-777")
        self.client.force_login(self.admin)
        stats_resp = self.client.get(reverse("bookings:stats"), {
            "date_from": self.start.date().isoformat(),
            "date_to": self.end.date().isoformat(),
        })
        self.assertEqual(stats_resp.status_code, 200)
        self.assertEqual(stats_resp.context["total"], 1)
        self.assertEqual(stats_resp.context["cancel_share"], 0)
from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone

from resources.models import Equipment, Room
from .models import Booking

User = get_user_model()
DATETIME_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M", "%Y-%m-%dT%H:%M:%S"]


class BookingForm(forms.ModelForm):
    start_at = forms.DateTimeField(
        label="Начало",
        input_formats=DATETIME_FORMATS,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}),
    )
    end_at = forms.DateTimeField(
        label="Окончание",
        input_formats=DATETIME_FORMATS,
        widget=forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control"}),
    )

    class Meta:
        model = Booking
        fields = ("room", "equipment", "start_at", "end_at", "responsible_user", "purpose")
        labels = {
            "room": "Аудитория",
            "equipment": "Оборудование",
            "responsible_user": "Ответственный пользователь",
            "purpose": "Цель бронирования",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["room"].queryset = Room.objects.filter(is_active=True)
        self.fields["equipment"].queryset = Equipment.objects.filter(is_active=True)
        self.fields["responsible_user"].queryset = User.objects.filter(is_active=True)
        self.fields["room"].required = False
        self.fields["equipment"].required = False
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"

    def clean(self):
        cleaned = super().clean()
        end_at = cleaned.get("end_at")
        if end_at and end_at <= timezone.now():
            self.add_error("end_at", "Нельзя бронировать прошедший интервал.")
        # «Ровно один ресурс» и «окончание позже начала» проверяет Booking.clean()
        return cleaned
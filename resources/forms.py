from django import forms

from .models import Equipment, Room


class RoomForm(forms.ModelForm):
    class Meta:
        model = Room
        fields = ("name", "room_type", "capacity", "location", "description", "is_active")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
            )


class EquipmentForm(forms.ModelForm):
    class Meta:
        model = Equipment
        fields = (
            "inventory_number", "name", "category", "condition",
            "room", "is_active", "notes",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = (
                "form-check-input" if isinstance(field.widget, forms.CheckboxInput) else "form-control"
            )
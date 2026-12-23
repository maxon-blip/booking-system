from django import forms
from django.contrib.auth.forms import UserCreationForm

from .models import User


class RegisterForm(UserCreationForm):
    full_name = forms.CharField(label="ФИО", max_length=150, required=True)
    email = forms.EmailField(label="Email", required=False)

    class Meta:
        model = User
        fields = ("username", "full_name", "email", "password1", "password2")
        labels = {"username": "Логин"}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
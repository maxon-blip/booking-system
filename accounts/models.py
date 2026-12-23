from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    class Role(models.TextChoices):
        USER = "USER", "Пользователь"
        ADMIN = "ADMIN", "Администратор"

    role = models.CharField(
        "Роль",
        max_length=10,
        choices=Role.choices,
        default=Role.USER,
    )
    full_name = models.CharField("ФИО", max_length=150, blank=True)

    class Meta:
        verbose_name = "пользователя"
        verbose_name_plural = "Пользователи"

    @property
    def is_admin_role(self):
        return self.role == self.Role.ADMIN

    def __str__(self):
        return self.full_name or self.username
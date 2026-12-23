from django.db import models


class Room(models.Model):
    class RoomType(models.TextChoices):
        SEMINAR = "SEMINAR", "Учебная аудитория"
        LECTURE = "LECTURE", "Лекционная"
        LAB = "LAB", "Лаборатория"
        COMPUTER = "COMPUTER", "Компьютерный класс"
        CONFERENCE = "CONFERENCE", "Конференц-зал"

    name = models.CharField("Название", max_length=80, unique=True)
    room_type = models.CharField("Тип", max_length=20, choices=RoomType.choices, default=RoomType.SEMINAR)
    capacity = models.PositiveIntegerField("Вместимость")
    location = models.CharField("Местоположение", max_length=150)
    description = models.TextField("Описание", blank=True)
    is_active = models.BooleanField("Доступна", default=True)
    created_at = models.DateTimeField("Создана", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "аудитория"
        verbose_name_plural = "Аудитории"

    def __str__(self):
        return f"{self.name} ({self.location})"


class Equipment(models.Model):
    class Category(models.TextChoices):
        PROJECTOR = "PROJECTOR", "Проектор"
        COMPUTER = "COMPUTER", "Компьютер"
        AUDIO = "AUDIO", "Аудиооборудование"
        OTHER = "OTHER", "Другое"

    class Condition(models.TextChoices):
        OK = "OK", "Исправно"
        NEEDS_REPAIR = "NEEDS_REPAIR", "Требует ремонта"
        BROKEN = "BROKEN", "Неисправно"

    inventory_number = models.CharField("Инвентарный номер", max_length=50, unique=True)
    name = models.CharField("Наименование", max_length=120)
    category = models.CharField("Категория", max_length=20, choices=Category.choices, default=Category.OTHER)
    condition = models.CharField("Состояние", max_length=20, choices=Condition.choices, default=Condition.OK)
    room = models.ForeignKey(
        Room,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="equipment",
        verbose_name="Аудитория",
    )
    is_active = models.BooleanField("Доступно", default=True)
    notes = models.TextField("Примечание", blank=True)
    created_at = models.DateTimeField("Создано", auto_now_add=True)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ("name",)
        verbose_name = "оборудование"
        verbose_name_plural = "Оборудование"

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"
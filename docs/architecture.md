# Архитектура

```text
Браузер (Bootstrap 5, адаптивная вёрстка)
   ↓ HTTP GET/POST + CSRF + сессия
Django (config/urls.py)
   ├─ accounts/  : User(AbstractUser), роль, вход/регистрация, @admin_required
   ├─ resources/ : Room, Equipment, каталоги, фильтры, расписание, CRUD админа
   └─ bookings/  : Booking, BookingHistory, формы, services.py, views, статистика
   ↓ ORM / миграции
SQLite (db.sqlite3)
```

## Слои
- `models.py` — таблицы, связи, ограничения (`end_at > start_at`, ровно один ресурс).
- `forms.py` — проверка полей и понятные сообщения об ошибках.
- `services.py` — доступность, запрет пересечений, права, транзакции, история.
- `views.py` — обработка запросов, фильтры, рендер шаблонов.
- `templates/` — интерфейс на основе `base.html`.

## Безопасность
Хеширование паролей Django; `@login_required` и `@admin_required`; проверка владельца
в `can_manage_booking()`; серверная проверка пересечений; CSRF-защита.

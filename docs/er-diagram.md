# Схема базы данных (ER)

```mermaid
erDiagram
    USER ||--o{ BOOKING : "создаёт"
    USER ||--o{ BOOKING : "ответственный"
    USER ||--o{ BOOKING_HISTORY : "изменяет"
    ROOM ||--o{ EQUIPMENT : "оснащена"
    ROOM ||--o{ BOOKING : "бронируется"
    EQUIPMENT ||--o{ BOOKING : "бронируется"
    BOOKING ||--o{ BOOKING_HISTORY : "история"

    USER {
        bigint id PK
        varchar username UK
        varchar password "хеш"
        varchar full_name
        varchar email
        varchar role "USER / ADMIN"
        boolean is_active
    }
    ROOM {
        bigint id PK
        varchar name UK
        varchar room_type
        int capacity
        varchar location
        boolean is_active
    }
    EQUIPMENT {
        bigint id PK
        varchar inventory_number UK
        varchar name
        varchar category
        varchar condition
        bigint room_id FK
        boolean is_active
    }
    BOOKING {
        bigint id PK
        bigint created_by_id FK
        bigint responsible_user_id FK
        bigint room_id FK
        bigint equipment_id FK
        datetime start_at
        datetime end_at
        varchar status "ACTIVE / CANCELLED / COMPLETED"
        varchar purpose
    }
    BOOKING_HISTORY {
        bigint id PK
        bigint booking_id FK
        bigint changed_by_id FK
        varchar action
        varchar old_status
        varchar new_status
        datetime old_start_at
        datetime new_start_at
        datetime old_end_at
        datetime new_end_at
        text comment
    }
```

В `Booking` заполнен ровно один из ресурсов: `room` ИЛИ `equipment`.
`BookingHistory` хранит все изменения статуса и интервала заявки.

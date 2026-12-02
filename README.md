# StayHub — бронирование отелей и авиабилетов

FastAPI + SQLAlchemy + PostgreSQL + Redis + Alembic, фронтенд на чистом HTML/CSS/JS.

## Быстрый старт (локально)

```bash
python -m venv .venv
.venv\Scripts\activate            # Windows
pip install -r requirements.txt

# настройте .env (пример — .env.example)
alembic upgrade head              # создать таблицы
python -m app.seed                # демо-данные
uvicorn app.main:app --reload
```

- Сайт: http://localhost:8000
- Swagger: http://localhost:8000/api/docs

Нет PostgreSQL? Поставьте в `.env` строку `DATABASE_URL=sqlite:///./booking.db`.

### Демо-аккаунты
| Роль | Email | Пароль |
|---|---|---|
| Гость | guest@stayhub.dev | guest12345 |
| Владелец отеля | owner@stayhub.dev | owner12345 |
| Админ | admin@stayhub.dev | admin12345 |

## Авиабилеты

Раздел **«Авиабилеты»** (`#/flights`): поиск рейсов по городам и дате, бронирование
с ФИО пассажиров, оплата (карта / PayPal / в аэропорту), «Мои билеты» с отменой и возвратом.
Админ во вкладках **«Рейсы»** и **«Авиабилеты»** добавляет, меняет и удаляет рейсы и видит все билеты.

- Демо-рейсы на 60 дней вперёд (Душанбе, Худжанд, Москва, Стамбул, Дубай, Ташкент…) добавляет `python -m app.seed`.
- Места считаются по активным билетам (`pending`, `confirmed`); при нехватке — ошибка 409.
- Отменить билет можно до вылета; оплаченный платёж переходит в `refunded`.
- Нельзя удалить рейс с активными билетами.

## ИИ-ассистент (Groq + MCP)

На всех страницах справа внизу есть **зелёная кнопка 💬** — она открывает чат с ИИ.
Ассистент ищет отели, показывает номера и цены, проверяет свободные даты,
показывает и создаёт/отменяет бронирования (только после подтверждения пользователя).
Отвечает на языке пользователя (таджикский, русский, английский…).

```
Браузер (frontend/js/chat.js)
   │  POST /api/ai/chat
   ▼
FastAPI (app/routers/ai.py) ──► Groq API (модель openai/gpt-oss-120b)
   │      ▲  вызовы инструментов
   ▼      │
MCP сервер (mcp_server/server.py) ──► база данных
```

### Настройка
1. Получите бесплатный ключ на https://console.groq.com
2. Добавьте в `.env`:
   ```
   GROQ_API_KEY=gsk_...
   GROQ_MODEL=openai/gpt-oss-120b
   ```
3. `pip install -r requirements.txt` и запустите сайт как обычно.

### Инструменты MCP сервера
| Инструмент | Что делает | Нужен вход |
|---|---|---|
| `list_cities` | города и количество отелей | нет |
| `search_hotels` | поиск отелей по городу, датам, цене | нет |
| `get_hotel_rooms` | отель и все его номера | нет |
| `check_availability` | свободные номера на даты + итоговая цена | нет |
| `my_bookings` | бронирования пользователя | да |
| `create_booking` | создать бронирование | да |
| `cancel_booking` | отменить бронирование | да |
| `list_flight_cities` | города, куда летают рейсы | нет |
| `search_flights` | поиск рейсов по городам и дате | нет |
| `my_flight_tickets` | авиабилеты пользователя | да |
| `book_flight` | забронировать авиабилет | да |
| `cancel_flight_ticket` | отменить авиабилет | да |

Токен пользователя бэкенд подставляет сам — ИИ его не видит и не может подделать.

### Подключение к Claude Desktop (демо)
Тот же MCP сервер работает и в Claude Desktop. Добавьте в
`%APPDATA%\Claude\claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "stayhub": {
      "command": "C:\путь\к\booking.com\.venv\Scripts\python.exe",
      "args": ["-m", "mcp_server"],
      "cwd": "C:\путь\к\booking.com",
      "env": {
        "PYTHONPATH": "C:\путь\к\booking.com",
        "MCP_USER_EMAIL": "guest@stayhub.dev"
      }
    }
  }
}
```
`MCP_USER_EMAIL` — от имени какого пользователя работают инструменты бронирования.
Перезапустите Claude Desktop и спросите: «Найди отель в Ташкенте на 10–12 декабря».

## Docker (PostgreSQL + Redis + API)

```bash
docker compose up --build
```
Миграции и демо-данные применяются автоматически при старте.

## Тесты
```bash
pytest -q
```
Тесты используют SQLite в памяти — БД и Redis не нужны.

## Структура

```
app/
  core/        config, security (JWT), deps (get_current_user, роли), cache (Redis)
  models/      User, Hotel, Room, Booking, Payment, Review, Flight, FlightBooking + enums
  schemas/     Pydantic-схемы запросов и ответов
  services/    бизнес-логика: бронирование, пароли, рейтинг
  routers/     auth, users, hotels, rooms, search, bookings, payments, reviews, admin, ai
  seed.py      демо-данные
  main.py      приложение + раздача фронтенда
mcp_server/    MCP сервер с инструментами бронирования (для ИИ)
alembic/       миграции
frontend/      index.html, css/, js/ (api.js, ui.js, app.js, chat.js, pages/)
tests/         pytest
```

## Основные эндпоинты (`/api/...`)

| Модуль | Эндпоинты |
|---|---|
| Auth | `POST /auth/register`, `/auth/login`, `/auth/refresh`, `/auth/logout` |
| Users | `GET/PATCH/DELETE /users/me`, `POST /users/me/change-password` |
| Hotels | `GET/POST /hotels`, `GET /hotels/my`, `GET/PATCH/DELETE /hotels/{id}` |
| Rooms | `GET /rooms/types`, `GET/POST /hotels/{id}/rooms`, `GET/PATCH/DELETE /rooms/{id}` |
| Search | `GET /search/cities`, `/search/hotels`, `/search/hotels/{id}/rooms` |
| Bookings | `POST /bookings`, `GET /bookings/my`, `/bookings/hotel/{id}`, `/bookings/{id}`, `POST /bookings/{id}/cancel` |
| Flights | `GET /flights/cities`, `/flights/search`, `/flights/{id}`, `POST /flights/bookings`, `GET /flights/bookings/my`, `POST /flights/bookings/{id}/cancel` |
| Payments | `POST /payments` (`booking_id` или `flight_booking_id`), `GET /payments/my`, `/payments/{id}` |
| Reviews | `POST /reviews`, `GET /reviews/hotel/{id}`, `DELETE /reviews/{id}` |
| Admin | `/admin/stats`, `/admin/users`, `/admin/hotels`, `/admin/bookings`, `/admin/flights`, `/admin/flight-bookings` |
| AI | `POST /ai/chat` — чат с ИИ-ассистентом |

## Бизнес-правила
- Даты пересекаются, если `старый.check_in < новый.check_out И старый.check_out > новый.check_in`.
- Номер занимают только брони со статусами `pending` и `confirmed`.
- Отмена возможна до даты заезда. Оплаченные платежи переходят в статус `refunded`.
- Отзыв — один на бронирование и только после выезда. После него рейтинг отеля пересчитывается.
- Logout и ротация refresh-токена работают через чёрный список `jti` в Redis.

## Деплой
1. Сервер с Docker → `git clone` → создать `.env` с надёжными `SECRET_KEY` и `POSTGRES_PASSWORD`.
2. `docker compose up -d --build`
3. Поставить Nginx/Caddy с HTTPS перед портом 8000.
4. CI (`.github/workflows/ci.yml`) запускает тесты и сборку Docker на каждый push.

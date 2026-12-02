"""
Заполняет базу демо-данными.
Запуск:  python -m app.seed

Если пользователи уже есть — пропускает отели, но добавляет рейсы, если их ещё нет.
"""
from datetime import date, datetime, time, timedelta

from app.database import SessionLocal
from app.models import Booking, Flight, Hotel, Payment, Review, Room, User
from app.models.enums import BookingStatus, PaymentStatus, UserRole
from app.services.hotel_service import update_hotel_rating
from app.services.password import hash_password

IMG = "https://images.unsplash.com/{}?auto=format&fit=crop&w=1200&q=80"

HOTEL_PHOTOS = [
    IMG.format("photo-1566073771259-6a8506099945"),
    IMG.format("photo-1551882547-ff40c63fe5fa"),
    IMG.format("photo-1542314831-068cd1dbfeeb"),
    IMG.format("photo-1520250497591-112f2f40a3f4"),
    IMG.format("photo-1571896349842-33c89424de2d"),
    IMG.format("photo-1564501049412-61c2a3083791"),
]
ROOM_PHOTOS = [
    IMG.format("photo-1582719478250-c89cae4dc85b"),
    IMG.format("photo-1611892440504-42a792e24d32"),
    IMG.format("photo-1590490360182-c33d57733427"),
    IMG.format("photo-1618773928121-c32242e63f39"),
]

HOTELS = [
    ("Silk Road Palace", "Ташкент", "ул. Амира Темура, 15", 5,
     "Роскошный отель в самом центре столицы с панорамным бассейном на крыше и спа-центром."),
    ("Registan View", "Самарканд", "ул. Регистан, 3", 4,
     "Уютный бутик-отель с видом на площадь Регистан. Идеально для ценителей истории."),
    ("Old City Inn", "Бухара", "ул. Хакикат, 21", 3,
     "Традиционный дом с внутренним двориком в шаге от Ляби-Хауз."),
    ("Bosphorus Bay Hotel", "Стамбул", "Beşiktaş, Çırağan Cd. 32", 5,
     "Элегантный отель на берегу Босфора с террасой и турецким хаммамом."),
    ("Marina Skyline", "Дубай", "Dubai Marina, Al Marsa St", 5,
     "Современный небоскрёб с видом на марину, инфинити-бассейн и пляж в 5 минутах."),
    ("Tashkent City Lights", "Ташкент", "Tashkent City, бульвар 7", 4,
     "Новый отель в деловом квартале Tashkent City. Быстрый Wi-Fi и коворкинг."),
]

ROOMS = [
    ("Стандарт", "double", 2, ["Wi-Fi", "Кондиционер", "Телевизор"]),
    ("Улучшенный с двумя кроватями", "twin", 2, ["Wi-Fi", "Кондиционер", "Мини-бар", "Сейф"]),
    ("Семейный", "family", 4, ["Wi-Fi", "Кондиционер", "Кухня", "Детская кроватка"]),
    ("Люкс с видом", "suite", 3, ["Wi-Fi", "Кондиционер", "Джакузи", "Мини-бар", "Вид на город"]),
]


# Аэропорты: город → IATA код
AIRPORTS = {
    "Душанбе": "DYU", "Худжанд": "LBD", "Ташкент": "TAS", "Самарканд": "SKD",
    "Бухара": "BHK", "Москва": "VKO", "Стамбул": "IST", "Дубай": "DXB",
}

# (откуда, куда, авиакомпания, код, время вылета, длительность мин, цена $, дни недели 0=пн)
ROUTES = [
    ("Душанбе", "Москва", "Somon Air", "SZ 201", time(6, 30), 270, 260, range(7)),
    ("Москва", "Душанбе", "Somon Air", "SZ 202", time(13, 40), 260, 255, range(7)),
    ("Душанбе", "Стамбул", "Turkish Airlines", "TK 255", time(4, 10), 330, 310, (0, 2, 4, 6)),
    ("Стамбул", "Душанбе", "Turkish Airlines", "TK 254", time(19, 5), 315, 300, (0, 2, 4, 6)),
    ("Душанбе", "Дубай", "flydubai", "FZ 343", time(9, 50), 195, 210, (1, 3, 5)),
    ("Дубай", "Душанбе", "flydubai", "FZ 342", time(4, 20), 185, 205, (1, 3, 5)),
    ("Душанбе", "Ташкент", "Uzbekistan Airways", "HY 616", time(11, 15), 75, 120, (0, 3, 5)),
    ("Ташкент", "Душанбе", "Uzbekistan Airways", "HY 615", time(8, 30), 75, 115, (0, 3, 5)),
    ("Душанбе", "Худжанд", "Somon Air", "SZ 101", time(7, 0), 55, 60, range(7)),
    ("Худжанд", "Душанбе", "Somon Air", "SZ 102", time(18, 30), 55, 60, range(7)),
    ("Худжанд", "Москва", "Somon Air", "SZ 215", time(8, 45), 255, 240, (1, 4, 6)),
    ("Ташкент", "Стамбул", "Uzbekistan Airways", "HY 271", time(10, 20), 300, 280, range(7)),
    ("Ташкент", "Дубай", "flydubai", "FZ 1716", time(14, 5), 210, 230, (0, 2, 4)),
    ("Ташкент", "Самарканд", "Uzbekistan Airways", "HY 51", time(7, 40), 60, 55, range(7)),
    ("Ташкент", "Бухара", "Uzbekistan Airways", "HY 59", time(17, 0), 75, 65, (1, 3, 5)),
    ("Стамбул", "Дубай", "Turkish Airlines", "TK 760", time(12, 30), 245, 220, range(7)),
]


def seed_flights(db, days: int = 60) -> int:
    """Рейсы на ближайшие `days` дней по расписанию ROUTES."""
    today = date.today()
    count = 0
    for offset in range(days):
        day = today + timedelta(days=offset)
        for src, dst, airline, number, dep_time, minutes, price, weekdays in ROUTES:
            if day.weekday() not in weekdays:
                continue
            departure = datetime.combine(day, dep_time)
            # Цена немного «плавает»: выходные и ближайшие дни дороже
            factor = 1 + (0.15 if day.weekday() >= 5 else 0) + (0.2 if offset < 3 else 0)
            db.add(Flight(
                flight_number=number, airline=airline,
                from_city=src, from_airport=AIRPORTS[src], to_city=dst, to_airport=AIRPORTS[dst],
                departure_at=departure, arrival_at=departure + timedelta(minutes=minutes),
                price=round(price * factor), seats_total=150 if minutes > 120 else 100,
                baggage_kg=23 if minutes > 120 else 20,
            ))
            count += 1
    return count


def run():
    db = SessionLocal()
    try:
        if not db.query(Flight).first():
            added = seed_flights(db)
            db.commit()
            print(f"Добавлено рейсов: {added}")

        if db.query(User).first():
            print("Пользователи и отели уже есть — пропускаем.")
            return

        admin = User(full_name="Администратор", email="admin@stayhub.dev",
                     hashed_password=hash_password("admin12345"), role=UserRole.ADMIN.value)
        owner = User(full_name="Алишер Каримов", email="owner@stayhub.dev",
                     hashed_password=hash_password("owner12345"), role=UserRole.HOTEL_OWNER.value)
        guest = User(full_name="Мадина Юсупова", email="guest@stayhub.dev",
                     hashed_password=hash_password("guest12345"), role=UserRole.CUSTOMER.value)
        db.add_all([admin, owner, guest])
        db.flush()

        hotels = []
        for i, (name, city, address, stars, description) in enumerate(HOTELS):
            hotel = Hotel(owner_id=owner.id, name=name, city=city, address=address, stars=stars,
                          description=description, image_url=HOTEL_PHOTOS[i % len(HOTEL_PHOTOS)])
            base_price = 40 + stars * 25
            for j, (room_name, room_type, capacity, amenities) in enumerate(ROOMS):
                hotel.rooms.append(Room(
                    name=room_name, room_type=room_type, capacity=capacity, amenities=amenities,
                    price_per_night=base_price + j * 35,
                    description=f"{room_name} номер площадью {20 + j * 10} м².",
                    photos=[ROOM_PHOTOS[j % len(ROOM_PHOTOS)]],
                ))
            db.add(hotel)
            hotels.append(hotel)
        db.flush()

        # Прошлые бронирования с отзывами, чтобы был рейтинг
        comments = [
            (5, "Потрясающий отель! Персонал очень внимательный, завтраки великолепные."),
            (4, "Отличное расположение и чистые номера. Немного шумно вечером."),
            (5, "Лучший отдых за последние годы, обязательно вернёмся."),
        ]
        for i, hotel in enumerate(hotels):
            rating, text = comments[i % len(comments)]
            room = hotel.rooms[0]
            check_in = date.today() - timedelta(days=20 + i)
            booking = Booking(user_id=guest.id, room_id=room.id, check_in=check_in,
                              check_out=check_in + timedelta(days=3), guests=2,
                              total_price=room.price_per_night * 3,
                              status=BookingStatus.COMPLETED.value)
            db.add(booking)
            db.flush()
            db.add(Payment(booking_id=booking.id, user_id=guest.id, amount=booking.total_price,
                           method="card", status=PaymentStatus.SUCCEEDED.value,
                           transaction_id=f"TX-SEED{booking.id:010d}"))
            db.add(Review(user_id=guest.id, hotel_id=hotel.id, booking_id=booking.id,
                          rating=rating, comment=text))

        # Одно прошедшее бронирование без отзыва — чтобы можно было протестировать отзыв
        room = hotels[1].rooms[1]
        check_in = date.today() - timedelta(days=7)
        db.add(Booking(user_id=guest.id, room_id=room.id, check_in=check_in,
                       check_out=check_in + timedelta(days=2), guests=2,
                       total_price=room.price_per_night * 2,
                       status=BookingStatus.CONFIRMED.value))
        db.commit()

        for hotel in hotels:
            update_hotel_rating(db, hotel)

        print("Готово! Демо-аккаунты:")
        print("  admin@stayhub.dev / admin12345")
        print("  owner@stayhub.dev / owner12345")
        print("  guest@stayhub.dev / guest12345")
    finally:
        db.close()


if __name__ == "__main__":
    run()

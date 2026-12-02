from datetime import date, timedelta

from app.models.booking import Booking


def dates(start_in_days, nights):
    check_in = date.today() + timedelta(days=start_in_days)
    return str(check_in), str(check_in + timedelta(days=nights))


def book(client, headers, room_id, start, nights, guests=2):
    check_in, check_out = dates(start, nights)
    return client.post("/api/bookings", headers=headers, json={
        "room_id": room_id, "check_in": check_in, "check_out": check_out, "guests": guests,
    })


def test_create_booking_and_total_price(client, customer, hotel_with_room):
    _, room = hotel_with_room
    res = book(client, customer, room["id"], 3, 3)
    assert res.status_code == 201
    assert res.json()["total_price"] == 300
    assert res.json()["status"] == "pending"
    assert res.json()["nights"] == 3


def test_overlap_is_rejected(client, customer, hotel_with_room):
    _, room = hotel_with_room
    assert book(client, customer, room["id"], 3, 3).status_code == 201
    assert book(client, customer, room["id"], 4, 1).status_code == 409   # внутри
    assert book(client, customer, room["id"], 1, 3).status_code == 409   # заходит слева
    assert book(client, customer, room["id"], 6, 2).status_code == 201   # выезд = заезд — можно


def test_invalid_dates(client, customer, hotel_with_room):
    _, room = hotel_with_room
    assert book(client, customer, room["id"], -1, 2).status_code == 400   # прошлое
    assert book(client, customer, room["id"], 3, 0).status_code == 400    # 0 ночей
    assert book(client, customer, room["id"], 3, 2, guests=3).status_code == 400  # вместимость


def test_cancel_frees_room_and_refunds(client, customer, hotel_with_room):
    _, room = hotel_with_room
    booking = book(client, customer, room["id"], 3, 2).json()

    payment = client.post("/api/payments", headers=customer,
                          json={"booking_id": booking["id"], "method": "card"}).json()
    assert payment["status"] == "succeeded"
    assert client.get(f"/api/bookings/{booking['id']}", headers=customer).json()["status"] == "confirmed"

    res = client.post(f"/api/bookings/{booking['id']}/cancel", headers=customer)
    assert res.json()["status"] == "cancelled"
    assert client.get("/api/payments/my", headers=customer).json()[0]["status"] == "refunded"

    assert book(client, customer, room["id"], 3, 2).status_code == 201


def test_cannot_pay_twice(client, customer, hotel_with_room):
    _, room = hotel_with_room
    booking = book(client, customer, room["id"], 3, 2).json()
    body = {"booking_id": booking["id"], "method": "cash"}
    assert client.post("/api/payments", headers=customer, json=body).json()["status"] == "pending"
    assert client.post("/api/payments", headers=customer, json=body).status_code == 400


def test_review_only_after_stay(client, customer, hotel_with_room, db):
    hotel, room = hotel_with_room
    booking = book(client, customer, room["id"], 3, 2).json()
    client.post("/api/payments", headers=customer, json={"booking_id": booking["id"], "method": "card"})

    review = {"booking_id": booking["id"], "rating": 5, "comment": "Отлично"}
    assert client.post("/api/reviews", headers=customer, json=review).status_code == 400

    # "перематываем время" — проживание закончилось
    db_booking = db.get(Booking, booking["id"])
    db_booking.check_in = date.today() - timedelta(days=3)
    db_booking.check_out = date.today() - timedelta(days=1)
    db.commit()

    assert client.post("/api/reviews", headers=customer, json=review).status_code == 201
    assert client.post("/api/reviews", headers=customer, json=review).status_code == 400  # второй раз нельзя

    detail = client.get(f"/api/hotels/{hotel['id']}").json()
    assert detail["rating"] == 5
    assert detail["reviews_count"] == 1


def test_admin_dashboard(client, admin, customer, hotel_with_room):
    _, room = hotel_with_room
    book(client, customer, room["id"], 3, 2)

    stats = client.get("/api/admin/stats", headers=admin).json()
    assert stats["hotels_total"] == 1
    assert stats["bookings_total"] == 1

    assert client.get("/api/admin/stats", headers=customer).status_code == 403

    users = client.get("/api/admin/users", headers=admin).json()
    guest = next(u for u in users if u["email"] == "guest@test.com")
    res = client.patch(f"/api/admin/users/{guest['id']}", headers=admin, json={"is_active": False})
    assert res.json()["is_active"] is False
    assert client.get("/api/users/me", headers=customer).status_code == 401

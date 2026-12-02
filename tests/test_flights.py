from datetime import datetime, timedelta


def make_flight(client, admin, **overrides):
    departure = (datetime.now() + timedelta(days=5)).replace(hour=10, minute=0, second=0, microsecond=0)
    data = {
        "flight_number": "SZ 201", "airline": "Somon Air",
        "from_city": "Душанбе", "from_airport": "dyu",
        "to_city": "Москва", "to_airport": "VKO",
        "departure_at": departure.isoformat(),
        "arrival_at": (departure + timedelta(hours=4, minutes=30)).isoformat(),
        "price": 250, "seats_total": 3,
    }
    data.update(overrides)
    return client.post("/api/admin/flights", headers=admin, json=data)


def test_admin_creates_flight_and_search_finds_it(client, admin):
    res = make_flight(client, admin)
    assert res.status_code == 201, res.text
    flight = res.json()
    assert flight["from_airport"] == "DYU"
    assert flight["seats_left"] == 3
    assert flight["duration_minutes"] == 270

    day = flight["departure_at"][:10]
    found = client.get("/api/flights/search", params={"from_city": "dushanbe", "to_city": "Маскав", "date": day}).json()
    assert [f["id"] for f in found] == [flight["id"]]
    assert client.get("/api/flights/cities").json() == ["Душанбе", "Москва"]


def test_customer_cannot_create_flight(client, customer):
    assert make_flight(client, customer).status_code == 403


def test_book_pay_and_cancel_flight(client, admin, customer):
    flight = make_flight(client, admin).json()

    res = client.post("/api/flights/bookings", headers=customer, json={
        "flight_id": flight["id"], "passengers": 2, "passenger_names": ["Али Валиев"],
    })
    assert res.status_code == 201, res.text
    booking = res.json()
    assert booking["total_price"] == 500
    assert booking["status"] == "pending"
    assert booking["passenger_names"] == ["Али Валиев", "Пассажир 2"]
    assert client.get(f"/api/flights/{flight['id']}").json()["seats_left"] == 1

    # Мест не хватает
    res = client.post("/api/flights/bookings", headers=customer, json={"flight_id": flight["id"], "passengers": 2})
    assert res.status_code == 409

    pay = client.post("/api/payments", headers=customer, json={"flight_booking_id": booking["id"], "method": "card"})
    assert pay.status_code == 201, pay.text
    assert pay.json()["flight_booking_id"] == booking["id"]
    assert pay.json()["booking_id"] is None

    my = client.get("/api/flights/bookings/my", headers=customer).json()
    assert my[0]["status"] == "confirmed"

    cancelled = client.post(f"/api/flights/bookings/{booking['id']}/cancel", headers=customer).json()
    assert cancelled["status"] == "cancelled"
    assert client.get("/api/payments/my", headers=customer).json()[0]["status"] == "refunded"
    assert client.get(f"/api/flights/{flight['id']}").json()["seats_left"] == 3


def test_payment_needs_exactly_one_target(client, customer):
    res = client.post("/api/payments", headers=customer, json={"method": "card"})
    assert res.status_code == 422
    res = client.post("/api/payments", headers=customer, json={"booking_id": 1, "flight_booking_id": 1})
    assert res.status_code == 422


def test_cannot_delete_flight_with_active_tickets(client, admin, customer):
    flight = make_flight(client, admin).json()
    client.post("/api/flights/bookings", headers=customer, json={"flight_id": flight["id"]})
    assert client.delete(f"/api/admin/flights/{flight['id']}", headers=admin).status_code == 400


def test_flight_validation(client, admin):
    departure = datetime.now() + timedelta(days=2)
    res = make_flight(client, admin, arrival_at=(departure - timedelta(hours=1)).isoformat(),
                      departure_at=departure.isoformat())
    assert res.status_code == 422

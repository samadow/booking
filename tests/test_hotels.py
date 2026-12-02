from datetime import date, timedelta


def test_customer_cannot_create_hotel(client, customer):
    res = client.post("/api/hotels", headers=customer, json={
        "name": "X", "city": "Ташкент", "address": "ул. 1",
    })
    assert res.status_code == 403


def test_hotel_crud(client, owner, hotel_with_room):
    hotel, room = hotel_with_room

    detail = client.get(f"/api/hotels/{hotel['id']}").json()
    assert detail["rooms"][0]["id"] == room["id"]
    assert detail["min_price"] == 100

    res = client.patch(f"/api/hotels/{hotel['id']}", headers=owner, json={"name": "Renamed"})
    assert res.json()["name"] == "Renamed"
    # кэш сброшен после изменения
    assert client.get(f"/api/hotels/{hotel['id']}").json()["name"] == "Renamed"

    assert client.get("/api/hotels", params={"city": "Ташк"}).json()[0]["id"] == hotel["id"]

    assert client.delete(f"/api/hotels/{hotel['id']}", headers=owner).status_code == 204
    assert client.get(f"/api/hotels/{hotel['id']}").status_code == 404


def test_other_owner_cannot_edit(client, hotel_with_room):
    from tests.conftest import register_and_login

    hotel, _ = hotel_with_room
    other, _ = register_and_login(client, "other@test.com", role="hotel_owner")
    res = client.patch(f"/api/hotels/{hotel['id']}", headers=other, json={"name": "Mine"})
    assert res.status_code == 403


def test_search_availability(client, customer, hotel_with_room):
    hotel, room = hotel_with_room
    check_in = date.today() + timedelta(days=5)
    params = {"city": "Ташкент", "check_in": str(check_in),
              "check_out": str(check_in + timedelta(days=2)), "guests": 2}

    results = client.get("/api/search/hotels", params=params).json()
    assert results[0]["available_rooms"] == 1

    client.post("/api/bookings", headers=customer, json={
        "room_id": room["id"], "check_in": params["check_in"], "check_out": params["check_out"], "guests": 2,
    })
    assert client.get("/api/search/hotels", params=params).json() == []

    # слишком много гостей
    params["guests"] = 5
    assert client.get("/api/search/hotels", params={"guests": 5}).json() == []

    # фильтр по цене
    assert client.get("/api/search/hotels", params={"max_price": 50}).json() == []
    assert len(client.get("/api/search/hotels", params={"max_price": 150}).json()) == 1

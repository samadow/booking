from tests.conftest import register_and_login


def test_register_and_login(client):
    res = client.post("/api/auth/register", json={
        "full_name": "Ali", "email": "Ali@Test.com", "password": "password123",
    })
    assert res.status_code == 201
    assert res.json()["email"] == "ali@test.com"
    assert res.json()["role"] == "customer"

    res = client.post("/api/auth/login", json={"email": "ali@test.com", "password": "password123"})
    assert res.status_code == 200
    assert "access_token" in res.json()


def test_duplicate_email(client):
    data = {"full_name": "Ali", "email": "a@test.com", "password": "password123"}
    client.post("/api/auth/register", json=data)
    assert client.post("/api/auth/register", json=data).status_code == 400


def test_cannot_register_as_admin(client):
    res = client.post("/api/auth/register", json={
        "full_name": "Hacker", "email": "h@test.com", "password": "password123", "role": "admin",
    })
    assert res.status_code == 422


def test_wrong_password(client):
    register_and_login(client, "a@test.com")
    res = client.post("/api/auth/login", json={"email": "a@test.com", "password": "wrong-pass"})
    assert res.status_code == 401


def test_me_requires_token(client):
    assert client.get("/api/users/me").status_code == 401


def test_refresh_rotation(client):
    _, tokens = register_and_login(client, "a@test.com")
    res = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert res.status_code == 200
    # старый refresh повторно использовать нельзя
    res = client.post("/api/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert res.status_code == 401


def test_logout_revokes_token(client):
    headers, tokens = register_and_login(client, "a@test.com")
    res = client.post("/api/auth/logout", headers=headers, json={"refresh_token": tokens["refresh_token"]})
    assert res.status_code == 204
    assert client.get("/api/users/me", headers=headers).status_code == 401


def test_profile_update_and_password_change(client, customer):
    res = client.patch("/api/users/me", headers=customer, json={"full_name": "New Name"})
    assert res.json()["full_name"] == "New Name"

    res = client.post("/api/users/me/change-password", headers=customer,
                      json={"old_password": "password123", "new_password": "newpassword1"})
    assert res.status_code == 204
    res = client.post("/api/auth/login", json={"email": "guest@test.com", "password": "newpassword1"})
    assert res.status_code == 200


def test_deactivate_account(client, customer):
    assert client.delete("/api/users/me", headers=customer).status_code == 204
    assert client.get("/api/users/me", headers=customer).status_code == 401
    res = client.post("/api/auth/login", json={"email": "guest@test.com", "password": "password123"})
    assert res.status_code == 403

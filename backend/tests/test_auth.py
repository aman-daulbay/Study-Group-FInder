def test_register_returns_201_without_password_hash(client):
    r = client.post(
        "/api/auth/register",
        json={"email": "Alice@Example.com", "password": "s3cret-pass", "display_name": "Alice"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "alice@example.com"
    assert body["display_name"] == "Alice"
    assert "password" not in r.text  # neither password nor password_hash


def test_register_duplicate_email_409(client, make_user):
    make_user("Alice")
    r = client.post(
        "/api/auth/register",
        json={"email": "ALICE@example.com", "password": "s3cret-pass", "display_name": "Alice2"},
    )
    assert r.status_code == 409


def test_login_returns_token(client, make_user):
    make_user("Alice")
    r = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "s3cret-pass"})
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "alice@example.com"
    assert "password_hash" not in r.text


def test_login_wrong_password_401(client, make_user):
    make_user("Alice")
    r = client.post("/api/auth/login", json={"email": "alice@example.com", "password": "wrong-pass"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid email or password"}


def test_no_token_401(client):
    for method, url in [("get", "/api/auth/me"), ("get", "/api/groups"), ("post", "/api/groups"), ("get", "/api/me/groups")]:
        r = getattr(client, method)(url)
        assert r.status_code == 401, url
        assert r.json() == {"detail": "Not authenticated"}
        assert r.headers["www-authenticate"] == "Bearer"


def test_bad_token_401(client):
    r = client.get("/api/auth/me", headers={"Authorization": "Bearer not-a-jwt"})
    assert r.status_code == 401
    assert r.json() == {"detail": "Invalid or expired token"}


def test_short_password_422(client):
    r = client.post("/api/auth/register", json={"email": "a@example.com", "password": "short", "display_name": "Al"})
    assert r.status_code == 422
    assert r.json()["detail"][0]["loc"] == ["body", "password"]


def test_bad_email_422(client):
    r = client.post("/api/auth/register", json={"email": "nope", "password": "s3cret-pass", "display_name": "Al"})
    assert r.status_code == 422

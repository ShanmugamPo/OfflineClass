"""Tests for /api/v1/auth: register, login, refresh, logout, and profile."""

from app.models import RefreshToken

AUTH = "/api/v1/auth"


def test_register_success(client):
    response = client.post(
        f"{AUTH}/register",
        json={"email": "new@example.com", "password": "password123", "full_name": "New User"},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "new@example.com"
    assert body["full_name"] == "New User"
    assert body["is_active"] is True
    assert "id" in body


def test_register_duplicate_email_conflicts(client, test_user):
    response = client.post(
        f"{AUTH}/register",
        json={"email": test_user.email, "password": "password123"},
    )
    assert response.status_code == 409


def test_register_rejects_short_password(client):
    response = client.post(
        f"{AUTH}/register",
        json={"email": "short@example.com", "password": "short"},
    )
    assert response.status_code == 422


def test_login_success(client, test_user):
    response = client.post(
        f"{AUTH}/login",
        json={"email": test_user.email, "password": "password123"},
    )
    assert response.status_code == 200
    body = response.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["token_type"] == "bearer"


def test_login_wrong_password(client, test_user):
    response = client.post(
        f"{AUTH}/login",
        json={"email": test_user.email, "password": "wrong-password"},
    )
    assert response.status_code == 401


def test_login_unknown_email(client):
    response = client.post(
        f"{AUTH}/login",
        json={"email": "nobody@example.com", "password": "password123"},
    )
    assert response.status_code == 401


def test_refresh_flow_issues_new_tokens(client, test_user):
    login_response = client.post(
        f"{AUTH}/login",
        json={"email": test_user.email, "password": "password123"},
    )
    old_refresh = login_response.json()["refresh_token"]

    refresh_response = client.post(f"{AUTH}/refresh", json={"refresh_token": old_refresh})
    assert refresh_response.status_code == 200
    body = refresh_response.json()
    assert "access_token" in body
    assert "refresh_token" in body
    assert body["refresh_token"] != old_refresh

    # Old refresh token is rotated out and can no longer be reused.
    reuse_response = client.post(f"{AUTH}/refresh", json={"refresh_token": old_refresh})
    assert reuse_response.status_code == 401


def test_refresh_rejects_invalid_token(client):
    response = client.post(f"{AUTH}/refresh", json={"refresh_token": "not-a-real-token"})
    assert response.status_code == 401


def test_me_requires_authentication(client):
    response = client.get(f"{AUTH}/me")
    assert response.status_code == 401


def test_me_get_returns_current_user(client, auth_headers, test_user):
    response = client.get(f"{AUTH}/me", headers=auth_headers)
    assert response.status_code == 200
    body = response.json()
    assert body["id"] == test_user.id
    assert body["email"] == test_user.email


def test_me_put_updates_full_name(client, auth_headers):
    response = client.put(
        f"{AUTH}/me",
        headers=auth_headers,
        json={"full_name": "Updated Name"},
    )
    assert response.status_code == 200
    assert response.json()["full_name"] == "Updated Name"


def test_logout_revokes_refresh_token(client, test_user, db_session):
    login_response = client.post(
        f"{AUTH}/login",
        json={"email": test_user.email, "password": "password123"},
    )
    refresh_token = login_response.json()["refresh_token"]

    logout_response = client.post(f"{AUTH}/logout", json={"refresh_token": refresh_token})
    assert logout_response.status_code == 204

    stored = (
        db_session.query(RefreshToken).filter(RefreshToken.token == refresh_token).first()
    )
    assert stored is not None
    assert stored.revoked is True

    # A revoked refresh token can no longer be exchanged for new tokens.
    refresh_response = client.post(f"{AUTH}/refresh", json={"refresh_token": refresh_token})
    assert refresh_response.status_code == 401


def test_logout_unknown_token_is_a_noop(client):
    response = client.post(f"{AUTH}/logout", json={"refresh_token": "does-not-exist"})
    assert response.status_code == 204

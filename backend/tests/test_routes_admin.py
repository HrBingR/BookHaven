from models.users import Users
import pytest


def test_get_all_users(client, db_session, headers):
    """
    Test GET /api/admin/users endpoint
    """
    # Call admin endpoint
    response = client.get("/api/admin/users", headers=headers)
    users = response.json

    assert response.status_code == 200
    assert any(u["username"] == "administrator" and u["role"] == "admin" for u in users)

def test_get_all_users_handles_exception(client, headers):
    """
    Test the `get_all_users` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.get("/api/admin/users", headers=headers)

        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

@pytest.mark.parametrize("auth,status", [
    ("headers_non_admin", 403), (None, 401), ("headers_expired", 401),
])
def test_change_role_denied(client, db_session, request, auth, status):
    headers = request.getfixturevalue(auth) if auth else {}
    response = client.patch("/api/admin/users/50/role", json={"role": "admin"}, headers=headers)
    assert response.status_code == status
    assert db_session.get(Users, 50).role == "user"


@pytest.mark.parametrize("target,role,status", [
    (50, "unknown", 400), (50, True, 400), (2, "user", 400), (600, "admin", 404),
])
def test_change_role_invalid(client, db_session, headers, target, role, status):
    response = client.patch(f"/api/admin/users/{target}/role", json={"role": role}, headers=headers)
    assert response.status_code == status
    assert "error" in response.json
    assert db_session.get(Users, 2).role == "admin"
    assert db_session.get(Users, 50).role == "user"


def test_change_role(client, db_session, headers):
    for role in ("editor", "admin", "user"):
        response = client.patch("/api/admin/users/50/role", json={"role": role}, headers=headers)
        assert response.status_code == 200
        assert response.json["success"] is True
        db_session.expire_all()
        assert db_session.get(Users, 50).role == role


def test_change_role_exceptions(client, headers):
    """
    Test the `change_role` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.patch(
            "/api/admin/users/50/role",
            json={"role": "admin"},
            headers=headers
        )

        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_reset_user_password(client, db_session, headers):
    """
    Test POST /api/admin/users/<user_id>/reset-password endpoint
    """
    import bcrypt
    response = client.post(
        f"/api/admin/users/50/reset-password",
        json={"new_password": "PASSWORD"},
        headers=headers
    )
    assert response.status_code == 200
    assert response.json["success"] is True

    # Verify change in the database
    updated_user = db_session.query(Users).filter_by(id=50).first()
    updated_user_hashed_pw = updated_user.password_hash
    assert bcrypt.checkpw("PASSWORD".encode('utf-8'),updated_user_hashed_pw.encode('utf-8'))

@pytest.mark.parametrize("payload", [None, {}, {"new_password": "  "}, {"new_password": 1}])
def test_reset_user_password_missing(client, db_session, headers, payload):
    user = db_session.get(Users, 50)
    previous = user.password_hash
    response = client.post("/api/admin/users/50/reset-password", headers=headers, json=payload)
    assert response.status_code == 400
    assert response.json["error"] == "No password submitted"
    db_session.refresh(user)
    assert user.password_hash == previous


def test_reset_user_password_oidc(client, db_session, headers):
    """
    Test POST /api/admin/users/<user_id>/reset-password endpoint
    """
    response = client.post(
        f"/api/admin/users/51/reset-password", json={"new_password": "ValidPass1!"},
        headers=headers
    )
    assert response.status_code == 400
    assert response.json["error"] == "Cannot reset passwords for OIDC-authenticated users."

def test_reset_user_password_not_exist(client, db_session, headers):
    """
    Test POST /api/admin/users/<user_id>/reset-password endpoint
    """
    response = client.post(
        f"/api/admin/users/600/reset-password", json={"new_password": "ValidPass1!"},
        headers=headers
    )
    assert response.status_code == 404
    assert response.json["error"] == "User not found."

def test_reset_user_password_exceptions(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.post(
            "/api/admin/users/50/reset-password", json={"new_password": "ValidPass1!"},
            headers=headers
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_register_user(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"john",
            "password":"P@ssw0rd",
            "email":"john@example.com"
        }
    )

    assert response.status_code == 200
    assert "added successfully" in response.json["message"]

def test_register_user_missing_fields(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"john",
            "password":"P@ssw0rd"
        }
    )

    assert response.status_code == 400
    assert "field(s) are required." in response.json["error"]

def test_register_user_missing_data(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
    )

    assert response.status_code == 400
    assert response.json["error"] == "No data submitted."

def test_register_user_invalid_password(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"john",
            "password":"123456",
            "email":"john@example.com"
        }
    )

    assert response.status_code == 400
    assert response.json["error"] == "Password must be at least 8 characters long."

def test_register_user_invalid_email(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"john",
            "password":"P@ssw0rd",
            "email":"john@examplecom"
        }
    )

    assert response.status_code == 400
    assert response.json["error"].startswith("Email validation error:")

def test_register_user_existing_username(client, headers):

    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"administrator",
            "password":"P@ssw0rd",
            "email":"jenny@example.com"
        }
    )

    assert response.status_code == 400
    assert "is already registered" in response.json["error"]

def test_register_user_existing_email(client, headers):
    response = client.post(
        "/api/admin/users/register",
        headers=headers,
        json={
            "username":"jenny",
            "password":"P@ssw0rd",
            "email":"other@example.com"
        }
    )

    assert response.status_code == 400
    assert "is already registered" in response.json["error"]

def test_register_user_exceptions(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.post(
            "/api/admin/users/register",
            headers=headers,
            json={
                "username":"john",
                "password":"P@ssw0rd",
                "email":"john@example.com"
            }
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_delete_user(client, db_session, headers):
    user = Users(username="delete_me", email="delete_me@example.com", role="user")
    db_session.add(user)
    db_session.commit()
    user_id = user.id
    response = client.delete(
        f"/api/admin/users/{user_id}/delete",
        headers=headers
    )

    assert response.status_code == 200
    assert response.json["message"] == "User successfully deleted."
    db_session.expire_all()
    assert db_session.get(Users, user_id) is None

def test_delete_user_unknown_id(client, headers):
    response = client.delete(
        "/api/admin/users/69/delete",
        headers=headers
    )

    assert response.status_code == 404
    assert response.json["error"] == "User not found."

def test_delete_user_invalid_id(client, headers):
    response = client.delete(
        "/api/admin/users/0/delete",
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "Invalid user ID."

def test_delete_user_exceptions(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.delete(
            "/api/admin/users/69/delete",
            headers=headers,
            json={
                "username":"john",
                "password":"P@ssw0rd",
                "email":"john@example.com"
            }
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_delete_user_sql_alchemy_error(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json
    from sqlalchemy.exc import SQLAlchemyError

    mock_session = MagicMock()
    mock_session.query.side_effect = SQLAlchemyError("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.delete(
            "/api/admin/users/69/delete",
            headers=headers,
            json={
                "username":"john",
                "password":"P@ssw0rd",
                "email":"john@example.com"
            }
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal database error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_change_email(client, headers):
    response = client.patch(
        "/api/admin/users/50/change-email",
        headers=headers,
        json={"new_email": "other6@example.com"}
    )

    assert response.status_code == 200
    assert response.json["message"] == "Email address successfully updated."

def test_change_email_no_data(client, headers):
    response = client.patch(
        "/api/admin/users/51/change-email",
        headers=headers
    )

    assert response.status_code == 400
    assert response.json["error"] == "New email address required."

def test_change_email_invalid_email(client, headers):
    response = client.patch(
        "/api/admin/users/51/change-email",
        headers=headers,
        json={"new_email": "other4@examplecom"}
    )

    assert response.status_code == 400
    assert response.json["error"].startswith("Email validation error:")

def test_change_email_invalid_user(client, headers):
    response = client.patch(
        "/api/admin/users/969/change-email",
        headers=headers,
        json={"new_email": "other5@example.com"}
    )

    assert response.status_code == 404
    assert response.json["error"] == "User not found."

def test_change_email_oidc(client, headers):
    response = client.patch(
        "/api/admin/users/51/change-email",
        headers=headers,
        json={"new_email": "other6@example.com"}
    )

    assert response.status_code == 400
    assert response.json["error"] == "Unlink OIDC before changing user's email address."

def test_change_email_exceptions(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.patch(
            "/api/admin/users/50/change-email",
            headers=headers,
            json={"new_email": "other3@example.com"}
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()

def test_reset_user_mfa(client, headers, db_session, logs):
    from bcrypt import hashpw, gensalt
    hashed_password = hashpw("P@ssw0rd".encode('utf-8'), gensalt()).decode('utf-8')
    other_user20 = Users(
        id=101,
        username="other20",
        email="other20@example.com",
        password_hash=hashed_password,
        auth_type="local",
        role="user",
        mfa_enabled=True,
        mfa_secret="gAAAAABnjOwcZtzHFzIsOj2PRs7tyeJCeeZWOwrC8Nyp1DpVqMN1Lx-BuDD3r1UVVsn9dd0LijbpCDqBQSNyPAp1i7wWyVQp_A=="
    )
    db_session.add(other_user20)
    db_session.commit()
    response = client.post(
        "/api/admin/users/101/reset-mfa",
        headers=headers,
    )
    assert response.status_code == 200
    assert "MFA successfully reset" in response.json["message"]
    assert "successfully reset UID" in logs.info
    db_session.delete(other_user20)
    db_session.commit()

def test_reset_user_mfa_user_not_exist(client, headers, db_session):
    response = client.post(
        "/api/admin/users/101/reset-mfa",
        headers=headers,
    )
    assert response.status_code == 404
    assert "User not found" in response.json["error"]

def test_reset_user_mfa_oidc(client, headers, db_session):
    response = client.post(
        "/api/admin/users/51/reset-mfa",
        headers=headers,
    )
    assert response.status_code == 400
    assert "Cannot reset MFA for OIDC-authenticated users" in response.json["error"]

def test_reset_user_mfa_exceptions(client, headers):
    """
    Test the `reset_user_password` endpoint to ensure it handles exceptions and returns
    the appropriate error message and status code.
    """
    # Mock the session and force it to raise an exception
    from unittest.mock import patch, MagicMock
    from flask import json

    mock_session = MagicMock()
    mock_session.query.side_effect = Exception("Simulated database failure")
    mock_get_session = MagicMock(return_value=mock_session)

    # Patch `get_session` to use the mocked session
    with patch("routes.admin.get_session", mock_get_session):
        # Send a GET request to the /api/admin/users endpoint
        response = client.post(
            "/api/admin/users/54/reset-mfa",
            headers=headers
        )
        # Ensure the response is a 500 error
        assert response.status_code == 500, "Expected a 500 Internal Server Error response."

        # Parse the JSON payload
        data = json.loads(response.data)

        # Verify the error message and details in the response
        assert data["error"] == "Internal server error. See logs for details.", "Unexpected error message in the response."

    # Ensure session was closed even after failure
    mock_session.close.assert_called_once()
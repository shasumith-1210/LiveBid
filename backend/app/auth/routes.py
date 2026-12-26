from flask import Blueprint, request, jsonify, make_response
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
import uuid

from ..extensions import db, limiter
from ..models import User
from . import sessions


def read_strings(*names):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None
    values = [data.get(name, "") for name in names]
    return values if all(isinstance(v, str) for v in values) else None


def access_token_for(user, family):
    claims = {"role": user.role, "sid": family}
    return create_access_token(identity=str(user.id), additional_claims=claims)


def public(user):
    return {k: getattr(user, k) for k in ("id", "username", "email", "full_name", "role")}


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# REGISTER
@auth_bp.post("/register")
@limiter.limit("10 per hour")
def register():
    values = read_strings("username", "email", "password", "full_name")
    if values is None:
        return {"error": "Invalid request body"}, 400
    username, email, password, full_name = values
    username, email, full_name = username.strip().lower(), email.strip().lower(), full_name.strip()
    if len(password.encode()) > 72:
        return {"error": "Password is too long"}, 400

    account_type = request.get_json().get("account_type", "buyer")
    if account_type not in ("buyer", "seller"):
        return {"error": "Account type must be buyer or seller"}, 400

    # Validate required fields
    if not all([username, email, password, full_name]):
        return {"error": "All fields are required"}, 400

    if len(username) < 3 or len(username) > 50:
        return {"error": "Username must be 3-50 characters"}, 400

    if "@" not in email or len(email) > 120:
        return {"error": "Invalid email address"}, 400

    if len(password) < 8:
        return {"error": "Password must be at least 8 characters"}, 400

    if len(full_name) > 100:
        return {"error": "Full name is too long"}, 400

    # Check existing username/email
    existing_user = User.query.filter(
        or_(
            User.username == username,
            User.email == email
        )
    ).first()

    if existing_user:
        return {"error": "Username or email already exists"}, 409

    # Create user
    user = User(
        username=username,
        email=email,
        full_name=full_name,
        role=account_type
    )
    user.set_password(password)

    try:
        db.session.add(user)
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"error": "Username or email already exists"}, 409

    return {
        "message": "Registration successful",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role
        }
    }, 201


# LOGIN
@auth_bp.post("/login")
@limiter.limit("5 per 15 minutes")
def login():
    values = read_strings("identifier", "password")
    if values is None or len(values[1].encode()) > 72:
        return {"error": "Invalid request body"}, 400
    identifier, password = values[0].strip().lower(), values[1]

    if not identifier or not password:
        return {"error": "Identifier and password are required"}, 400

    user = User.query.filter(
        or_(
            User.username == identifier,
            User.email == identifier
        )
    ).first()

    if not user or not user.check_password(password):
        return {"error": "Invalid username/email or password"}, 401

    if not user.is_active:
        return {"error": "Account is inactive"}, 403

    family = str(uuid.uuid4())
    response = jsonify(message="Login successful", access_token=access_token_for(user, family), user=public(user))
    return sessions.issue(response, user.id, family)


@auth_bp.get("/csrf")
def csrf_token():
    # Only origins allowed by CORS can read this response.
    response = jsonify(csrf_token=request.cookies.get(sessions.CSRF))
    response.headers["Cache-Control"] = "no-store"
    return response


@auth_bp.post("/refresh")
def refresh():
    row, error = sessions.current()
    if error:
        return error
    family = row.family
    spent = sessions.rotate(row)
    if spent == "race":
        return {"error": "Session was just refreshed. Retry."}, 409
    if spent == "invalid":
        return sessions.clear(make_response({"error": "Session expired"}, 401))
    user, expires = spent
    response = jsonify(access_token=access_token_for(user, family), user=public(user))
    return sessions.issue(response, user.id, family, expires)


@auth_bp.post("/logout")
def logout():
    row, error = sessions.current()
    if error and error[1] == 403:
        return error
    if row:
        sessions.revoke(row.family)
    return sessions.clear(make_response({"message": "Signed out"}))


# GET CURRENT USER
@auth_bp.get("/me")
@jwt_required()
def get_current_user():
    user_id = get_jwt_identity()
    user = db.session.get(User, int(user_id))

    if not user or not user.is_active:
        return {"error": "User not found or inactive"}, 404

    return {
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role
        }
    }, 200

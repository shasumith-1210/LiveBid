from flask import Blueprint, request
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError

from ..extensions import db, limiter
from ..models import User


auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# REGISTER
@auth_bp.post("/register")
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip().lower()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")
    full_name = data.get("full_name", "").strip()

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
        full_name=full_name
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
            "full_name": user.full_name
        }
    }, 201


# LOGIN
@auth_bp.post("/login")
@limiter.limit("5 per 15 minutes")
def login():
    data = request.get_json(silent=True) or {}

    identifier = data.get("identifier", "").strip().lower()
    password = data.get("password", "")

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

    access_token = create_access_token(
        identity=str(user.id),
        additional_claims={"role": user.role}
    )

    return {
        "message": "Login successful",
        "access_token": access_token,
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role
        }
    }, 200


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

from flask import Blueprint, request, jsonify, make_response, current_app
from flask_jwt_extended import (
    create_access_token,
    jwt_required,
    get_jwt_identity
)
from sqlalchemy import or_, update
from sqlalchemy.exc import IntegrityError
import uuid
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from ..extensions import db, limiter
from ..models import (User, RefreshToken, PasswordResetToken, EmailVerificationToken,)
from . import sessions
from .email_service import (send_password_reset_email, send_verification_email,)
from ..sockets.events import disconnect_user_sockets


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
    return {
        "id": user.id,
        "username": user.username,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "created_at": user.created_at.isoformat() if user.created_at else None
    }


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

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    now = datetime.now(timezone.utc)

    verification_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=now + timedelta(hours=24),
    )

    db.session.add(verification_token)
    db.session.commit()

    verification_url = (
        f"{current_app.config['FRONTEND_URL']}/verify-email"
        f"?token={raw_token}"
    )

    try:
        send_verification_email(user.email, verification_url)
    except Exception:
        current_app.logger.exception(
            "Verification email delivery failed"
        )

    return {
        "message": "Registration successful. Please check your email to verify your account.",
        "user": {
            "id": user.id,
            "username": user.username,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
        },
    }, 201

# VERIFY EMAIL
@auth_bp.post("/verify-email")
@limiter.limit("10 per hour")
def verify_email():
    values = read_strings("token")
    if values is None or not values[0]:
        return {"error": "Invalid or expired verification link"}, 400

    token_hash = hashlib.sha256(values[0].encode()).hexdigest()

    verification_token = EmailVerificationToken.query.filter_by(
        token_hash=token_hash
    ).first()

    now = datetime.now(timezone.utc)

    if not verification_token or verification_token.used_at is not None:
        return {"error": "Invalid or expired verification link"}, 400

    expires_at = verification_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        return {"error": "Invalid or expired verification link"}, 400

    user = db.session.get(User, verification_token.user_id)

    if not user or not user.is_active:
        return {"error": "Invalid or expired verification link"}, 400

    # Atomically consume the token. Only one concurrent request can succeed.
    result = db.session.execute(
        update(EmailVerificationToken)
        .where(
            EmailVerificationToken.id == verification_token.id,
            EmailVerificationToken.used_at.is_(None),
            EmailVerificationToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )

    if result.rowcount != 1:
        db.session.rollback()
        return {"error": "Invalid or expired verification link"}, 400

    user.is_verified = True
    db.session.commit()

    return {"message": "Email verified successfully. You can now sign in."}, 200

# RESEND VERIFICATION EMAIL
@auth_bp.post("/resend-verification")
@limiter.limit("5 per hour")
def resend_verification():
    values = read_strings("email")

    if values is None:
        return {"error": "Invalid request body"}, 400

    email = values[0].strip().lower()

    if not email or len(email) > 120 or "@" not in email:
        return {"error": "Invalid email address"}, 400

    generic_response = {
        "message": "If an unverified account exists for that email, a verification link will be sent."
    }

    user = User.query.filter_by(
        email=email,
        is_active=True,
        is_verified=False,
    ).first()

    if not user:
        return generic_response, 200

    now = datetime.now(timezone.utc)

    EmailVerificationToken.query.filter_by(
        user_id=user.id,
        used_at=None,
    ).update({"used_at": now})

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

    verification_token = EmailVerificationToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=now + timedelta(hours=24),
    )

    db.session.add(verification_token)
    db.session.commit()

    verification_url = (
        f"{current_app.config['FRONTEND_URL']}/verify-email"
        f"?token={raw_token}"
    )

    try:
        send_verification_email(user.email, verification_url)
    except Exception:
        current_app.logger.exception(
            "Verification email delivery failed"
        )

    response = jsonify(generic_response)
    response.headers["Cache-Control"] = "no-store"
    return response, 200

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

    user = User.query.populate_existing().filter(
        or_(
            User.username == identifier,
            User.email == identifier
        )
    ).first()

    if not user or not user.check_password(password):
        return {"error": "Invalid username/email or password"}, 401

    if not user.is_active:
        return {"error": "Account is inactive"}, 403

    if not user.is_verified:
        return {
            "error": "Please verify your email before signing in.",
            "code": "EMAIL_NOT_VERIFIED",
        }, 403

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
    user = db.session.get(User, int(get_jwt_identity()))

    if not user or not user.is_active:
        return {"error": "User not found or inactive"}, 404

    return {"user": public(user)}, 200


# UPDATE PROFILE
@auth_bp.patch("/me")
@jwt_required()
def update_profile():
    user = db.session.get(User, int(get_jwt_identity()))

    if not user or not user.is_active:
        return {"error": "User not found or inactive"}, 404

    data = request.get_json(silent=True)
    allowed = {"username", "email", "full_name"}

    if not isinstance(data, dict) or not data or not set(data).issubset(allowed):
        return {"error": "Provide valid profile fields"}, 400

    if not all(isinstance(value, str) for value in data.values()):
        return {"error": "Profile fields must be text"}, 400

    updates = {key: value.strip() for key, value in data.items()}

    if "username" in updates:
        updates["username"] = updates["username"].lower()
        if not 3 <= len(updates["username"]) <= 50:
            return {"error": "Username must be 3-50 characters"}, 400

    if "email" in updates:
        updates["email"] = updates["email"].lower()
        if "@" not in updates["email"] or len(updates["email"]) > 120:
            return {"error": "Invalid email address"}, 400

    if "full_name" in updates:
        if not updates["full_name"] or len(updates["full_name"]) > 100:
            return {"error": "Full name must be 1-100 characters"}, 400

    if any(not value for value in updates.values()):
        return {"error": "Profile fields cannot be empty"}, 400

    duplicate = User.query.filter(
        User.id != user.id,
        or_(
            User.username == updates.get("username", user.username),
            User.email == updates.get("email", user.email)
        )
    ).first()

    if duplicate:
        return {"error": "Username or email already exists"}, 409


    email_changed = (
        "email" in updates and updates["email"] != user.email
    )

    for key, value in updates.items():
        setattr(user, key, value)

    verification_url = None

    if email_changed:
        # A new email address must be verified again.
        user.is_verified = False

        now = datetime.now(timezone.utc)
        raw_token = secrets.token_urlsafe(32)
        token_hash = hashlib.sha256(raw_token.encode()).hexdigest()

        db.session.add(EmailVerificationToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=now + timedelta(hours=24),
        ))

        # Invalidate all existing sessions after the email change.
        db.session.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )

        verification_url = (
            f"{current_app.config['FRONTEND_URL']}/verify-email"
            f"?token={raw_token}"
        )

    try:
        db.session.commit()
    except IntegrityError:
        db.session.rollback()
        return {"error": "Username or email already exists"}, 409

    if email_changed:
        disconnect_user_sockets(user.id)

        try:
            send_verification_email(user.email, verification_url)
        except Exception:
            current_app.logger.exception(
                "Verification email delivery failed after email change"
            )

        response = jsonify({
            "message": (
                "Email updated. Please verify your new email address "
                "before signing in again."
            ),
            "user": public(user),
        })
        response.headers["Cache-Control"] = "no-store"
        return response, 200

    return {"message": "Profile updated successfully", "user": public(user)}, 200


# CHANGE PASSWORD
@auth_bp.post("/change-password")
@jwt_required()
def change_password():
    values = read_strings("current_password", "new_password")

    if values is None:
        return {"error": "Invalid request body"}, 400

    current_password, new_password = values

    if not current_password or not new_password:
        return {"error": "Both passwords are required"}, 400

    if len(current_password.encode()) > 72 or len(new_password.encode()) > 72:
        return {"error": "Password is too long"}, 400

    if len(new_password) < 8:
        return {"error": "New password must be at least 8 characters"}, 400

    user = db.session.get(User, int(get_jwt_identity()))

    if not user or not user.is_active:
        return {"error": "User not found or inactive"}, 404

    if not user.check_password(current_password):
        return {"error": "Current password is incorrect"}, 400

    if current_password == new_password:
        return {"error": "New password must be different"}, 400

    user.set_password(new_password)

    db.session.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None)
        )
        .values(revoked_at=datetime.now(timezone.utc))
    )

    db.session.commit()
    disconnect_user_sockets(user.id)

    return {"message": "Password changed successfully"}, 200

# REQUEST PASSWORD RESET
@auth_bp.post("/forgot-password")
@limiter.limit("5 per hour")
def request_password_reset():
    values = read_strings("email")
    if values is None:
        return {"error": "Invalid request body"}, 400

    email = values[0].strip().lower()
    if not email or len(email) > 120 or "@" not in email:
        return {"error": "Invalid email address"}, 400

    generic_response = {
        "message": "If an account exists for that email, a password reset link will be sent."
    }

    user = User.query.filter_by(email=email, is_active=True).first()
    if not user:
        return generic_response, 200

    raw_token = secrets.token_urlsafe(32)
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    now = datetime.now(timezone.utc)

    # Invalidate any previously issued, unused reset links.
    PasswordResetToken.query.filter_by(
        user_id=user.id, used_at=None
    ).update({"used_at": now})

    reset_token = PasswordResetToken(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=now + timedelta(minutes=30),
    )
    db.session.add(reset_token)
    db.session.commit()

    reset_url = (
        f"{current_app.config['FRONTEND_URL']}/reset-password"
        f"?token={raw_token}"
    )

    try:
        send_password_reset_email(user.email, reset_url)
    except Exception:
        # Do not expose account existence or email delivery errors to the caller.
        current_app.logger.exception("Password reset email delivery failed")

    response = jsonify(generic_response)
    response.headers["Cache-Control"] = "no-store"
    return response, 200


# RESET PASSWORD
@auth_bp.post("/reset-password")
@limiter.limit("10 per hour")
def reset_password():
    values = read_strings("token", "password")
    if values is None:
        return {"error": "Invalid request body"}, 400

    raw_token, new_password = values

    if not raw_token:
        return {"error": "Invalid or expired reset link"}, 400

    if len(new_password.encode()) > 72:
        return {"error": "Password is too long"}, 400

    if len(new_password) < 8:
        return {"error": "Password must be at least 8 characters"}, 400

    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    reset_token = PasswordResetToken.query.filter_by(
        token_hash=token_hash
    ).first()

    now = datetime.now(timezone.utc)

    if not reset_token or reset_token.used_at is not None:
        return {"error": "Invalid or expired reset link"}, 400

    expires_at = reset_token.expires_at
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)

    if expires_at <= now:
        return {"error": "Invalid or expired reset link"}, 400

    user = db.session.get(User, reset_token.user_id)
    if not user or not user.is_active:
        return {"error": "Invalid or expired reset link"}, 400

    # Atomically consume the token before changing the password.
    result = db.session.execute(
        update(PasswordResetToken)
        .where(
            PasswordResetToken.id == reset_token.id,
            PasswordResetToken.used_at.is_(None),
            PasswordResetToken.expires_at > now,
        )
        .values(used_at=now)
        .execution_options(synchronize_session=False)
    )

    if result.rowcount != 1:
        db.session.rollback()
        return {"error": "Invalid or expired reset link"}, 400

    user.set_password(new_password)

    # Revoke every refresh session belonging to this user.
    # The JWT blocklist also checks these session families.
    db.session.execute(
        update(RefreshToken)
        .where(
            RefreshToken.user_id == user.id,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now)
    )

    db.session.commit()
    disconnect_user_sockets(user.id)

    response = jsonify(message="Password reset successfully. Please sign in.")
    response.headers["Cache-Control"] = "no-store"
    return response, 200

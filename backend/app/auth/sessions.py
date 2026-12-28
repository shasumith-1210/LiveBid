import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from flask import current_app, request
from sqlalchemy import update

from ..extensions import db
from ..models import RefreshToken, User

COOKIE, CSRF = "livebid_refresh", "livebid_csrf"


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def now():
    return datetime.now(timezone.utc)


def aware(value):
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def issue(response, user_id, family, expires=None):
    token, csrf = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    expires = expires or now() + timedelta(days=14)
    db.session.add(RefreshToken(user_id=user_id, family=family,
                                token_hash=digest(token), csrf_hash=digest(csrf), expires_at=expires))
    db.session.commit()
    options = dict(expires=expires, samesite="Lax", secure=current_app.config["REFRESH_COOKIE_SECURE"])
    response.set_cookie(COOKIE, token, httponly=True, path="/api/auth", **options)
    response.set_cookie(CSRF, csrf, httponly=True, path="/api/auth", **options)
    return response



def revoke(family):
    db.session.execute(
        update(RefreshToken)
        .where(
            RefreshToken.family == family,
            RefreshToken.revoked_at.is_(None),
        )
        .values(revoked_at=now())
    )
    db.session.commit()

    # Disconnect sockets only after the revocation is committed.
    from ..sockets.events import disconnect_session_sockets
    disconnect_session_sockets(family)

def current():
    """Return (row, error). The CSRF header must match the value bound to the cookie."""
    token = request.cookies.get(COOKIE)
    row = RefreshToken.query.filter_by(token_hash=digest(token)).first() if token else None
    if not row:
        return None, ({"error": "Session expired"}, 401)
    sent = digest(request.headers.get("X-CSRF-Token", ""))
    if not hmac.compare_digest(sent, row.csrf_hash):
        return None, ({"error": "CSRF check failed"}, 403)
    return row, None


def is_live(family):
    return RefreshToken.query.filter_by(family=family, revoked_at=None).first() is not None


def rotate(row):
    """Spend a token; the caller's issue() commits the successor in the same transaction.

    Returns (user, expires), "race" (another tab just rotated it) or "invalid".
    """
    token_id, family, user_id, expires = row.id, row.family, row.user_id, aware(row.expires_at)
    spent = db.session.execute(update(RefreshToken).where(
        RefreshToken.id == token_id, RefreshToken.revoked_at.is_(None)).values(revoked_at=now())).rowcount
    if not spent:
        db.session.rollback()
        used = db.session.get(RefreshToken, token_id, populate_existing=True)
        grace = timedelta(seconds=current_app.config["REFRESH_REUSE_GRACE_SECONDS"])
        if used.revoked_at and now() - aware(used.revoked_at) < grace and is_live(family):
            return "race"
        revoke(family)
        return "invalid"
    user = db.session.get(User, user_id)
    if expires <= now() or not user or not user.is_active or not user.is_verified:
        revoke(family)
        return "invalid"
    return user, expires


def clear(response):
    response.delete_cookie(COOKIE, path="/api/auth")
    response.delete_cookie(CSRF, path="/api/auth")
    return response

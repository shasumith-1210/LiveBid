from datetime import datetime, timezone

from flask import Blueprint, request
from flask_jwt_extended import current_user, jwt_required
from sqlalchemy import func

from ..extensions import db
from ..auth.roles import admin_required
from ..sockets.events import disconnect_user_sockets
from ..models import Auction, Bid, RefreshToken, User

admin_bp = Blueprint("admin", __name__, url_prefix="/api/admin")


@admin_bp.get("/overview")
@jwt_required()
@admin_required
def overview():
    return {
        "total_users": db.session.query(func.count(User.id)).scalar() or 0,
        "total_auctions": db.session.query(func.count(Auction.id)).scalar() or 0,
        "total_bids": db.session.query(func.count(Bid.id)).scalar() or 0,
        "active_auctions": db.session.query(func.count(Auction.id))
            .filter(Auction.status == "active").scalar() or 0,
    }, 200


@admin_bp.get("/users")
@jwt_required()
@admin_required
def list_users():
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(100, max(1, int(request.args.get("per_page", 20))))
    except (TypeError, ValueError):
        return {"error": "Invalid pagination parameters"}, 400

    pagination = User.query.order_by(User.id.desc()).paginate(
        page=page, per_page=per_page, error_out=False
    )

    return {
        "users": [
            {
                "id": user.id,
                "username": user.username,
                "full_name": user.full_name,
                "role": user.role,
                "is_active": user.is_active,
                "is_verified": user.is_verified,
                "created_at": user.created_at.isoformat() if user.created_at else None,
            }
            for user in pagination.items
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages,
        },
    }, 200


@admin_bp.patch("/users/<int:user_id>/status")
@jwt_required()
@admin_required
def update_user_status(user_id):
    data = request.get_json(silent=True) or {}
    is_active = data.get("is_active")

    if type(is_active) is not bool:
        return {"error": "is_active must be true or false"}, 400

    if user_id == current_user.id and not is_active:
        return {"error": "You cannot suspend your own account"}, 400

    user = db.session.get(User, user_id)
    if user is None:
        return {"error": "User not found"}, 404

    if user.role == "admin":
        return {"error": "Administrator accounts cannot be changed here"}, 403

    try:
        user.is_active = is_active

        if not is_active:
            db.session.query(RefreshToken).filter(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            ).update(
                {"revoked_at": datetime.now(timezone.utc)},
                synchronize_session=False,
            )

        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    if not is_active:
        disconnect_user_sockets(user.id)

    return {
        "message": "User account activated" if is_active else "User account suspended",
        "user": {
            "id": user.id,
            "username": user.username,
            "is_active": user.is_active,
        },
    }, 200

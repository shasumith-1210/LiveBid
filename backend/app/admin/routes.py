from datetime import datetime, timezone

from flask import Blueprint, request
from flask_jwt_extended import current_user, jwt_required
from sqlalchemy import func, or_

from ..extensions import db
from ..auth.roles import admin_required
from ..sockets.events import disconnect_user_sockets
from ..models import Auction, AuctionResult, Bid, Notification, RefreshToken, User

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
            .filter(
                Auction.status == "active",
                Auction.deleted_at.is_(None)
            ).scalar() or 0,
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




# ADMIN: LIST ALL AUCTIONS
@admin_bp.get("/auctions")
@jwt_required()
@admin_required
def list_auctions():
    try:
        page = max(1, int(request.args.get("page", 1)))
        per_page = min(100, max(1, int(request.args.get("per_page", 20))))
    except (TypeError, ValueError):
        return {"error": "Invalid pagination parameters"}, 400

    include_deleted = request.args.get("include_deleted", "true").lower()

    if include_deleted not in ("true", "false", "1", "0"):
        return {"error": "include_deleted must be true or false"}, 400

    query = Auction.query.join(User, User.id == Auction.seller_id)

    if include_deleted in ("false", "0"):
        query = query.filter(Auction.deleted_at.is_(None))

    status = request.args.get("status", "").strip()
    if status:
        query = query.filter(Auction.status == status)

    search = request.args.get("search", "").strip()
    if search:
        pattern = f"%{search}%"
        query = query.filter(
            or_(
                Auction.title.ilike(pattern),
                User.username.ilike(pattern),
                User.full_name.ilike(pattern)
            )
        )

    pagination = query.order_by(Auction.created_at.desc()).paginate(
        page=page,
        per_page=per_page,
        error_out=False
    )

    auction_ids = [auction.id for auction in pagination.items]

    bid_counts = {}
    if auction_ids:
        counts = db.session.query(
            Bid.auction_id,
            func.count(Bid.id)
        ).filter(
            Bid.auction_id.in_(auction_ids)
        ).group_by(Bid.auction_id).all()

        bid_counts = dict(counts)

    return {
        "auctions": [
            {
                "id": auction.id,
                "title": auction.title,
                "description": auction.description,
                "category": auction.category,
                "currency": auction.currency,
            "image": auction.image_key[7:] if auction.image_key and auction.image_key.startswith("preset:") else None,
            "image_url": f"/api/uploads/{auction.image_key}" if auction.image_key and not auction.image_key.startswith("preset:") else None,
                "starting_price": str(auction.starting_price),
                "minimum_increment": str(auction.minimum_increment),
                "highest_bid": str(auction.highest_bid) if auction.highest_bid is not None else None,
                "status": auction.status,
                "start_time": auction.start_time.isoformat(),
                "end_time": auction.end_time.isoformat(),
                "created_at": auction.created_at.isoformat(),
                "bid_count": bid_counts.get(auction.id, 0),
                "seller": {
                    "id": auction.seller.id,
                    "username": auction.seller.username,
                    "full_name": auction.seller.full_name,
                    "email": auction.seller.email
                },
                "deleted_at": auction.deleted_at.isoformat() if auction.deleted_at else None,
                "deleted_by_id": auction.deleted_by_id
            }
            for auction in pagination.items
        ],
        "pagination": {
            "page": pagination.page,
            "per_page": pagination.per_page,
            "total": pagination.total,
            "pages": pagination.pages
        }
    }, 200


# ADMIN: AUCTION DETAILS AND COMPLETE BID HISTORY
@admin_bp.get("/auctions/<int:auction_id>")
@jwt_required()
@admin_required
def admin_auction_detail(auction_id):
    auction = db.session.get(Auction, auction_id)

    if auction is None:
        return {"error": "Auction not found"}, 404

    bids = Bid.query.filter_by(
        auction_id=auction_id
    ).order_by(
        Bid.created_at.asc(),
        Bid.id.asc()
    ).all()

    result = auction.result

    return {
        "auction": {
            "id": auction.id,
            "title": auction.title,
            "description": auction.description,
            "category": auction.category,
            "currency": auction.currency,
            "image": auction.image_key[7:] if auction.image_key and auction.image_key.startswith("preset:") else None,
            "image_url": f"/api/uploads/{auction.image_key}" if auction.image_key and not auction.image_key.startswith("preset:") else None,
            "starting_price": str(auction.starting_price),
            "minimum_increment": str(auction.minimum_increment),
            "highest_bid": str(auction.highest_bid) if auction.highest_bid is not None else None,
            "highest_bidder_id": auction.highest_bidder_id,
            "status": auction.status,
            "start_time": auction.start_time.isoformat(),
            "end_time": auction.end_time.isoformat(),
            "total_extension_seconds": auction.total_extension_seconds,
            "created_at": auction.created_at.isoformat(),
            "updated_at": auction.updated_at.isoformat(),
            "seller": {
                "id": auction.seller.id,
                "username": auction.seller.username,
                "full_name": auction.seller.full_name,
                "email": auction.seller.email
            },
            "deleted_at": auction.deleted_at.isoformat() if auction.deleted_at else None,
            "deleted_by": {
                "id": auction.deleted_by.id,
                "username": auction.deleted_by.username
            } if auction.deleted_by else None,
            "bids": [
                {
                    "id": bid.id,
                    "amount": str(bid.amount),
                    "bidder_id": bid.bidder_id,
                    "bidder_username": bid.bidder.username,
                    "bidder_full_name": bid.bidder.full_name,
                    "created_at": bid.created_at.isoformat()
                }
                for bid in bids
            ],
            "result": {
                "id": result.id,
                "winner_id": result.winner_id,
                "winner_username": result.winner.username if result.winner else None,
                "final_price": str(result.final_price) if result.final_price is not None else None,
                "completed_at": result.completed_at.isoformat()
            } if result else None
        }
    }, 200


# ADMIN: SOFT DELETE ANY AUCTION
@admin_bp.delete("/auctions/<int:auction_id>/soft-delete")
@jwt_required()
@admin_required
def admin_soft_delete_auction(auction_id):
    auction = Auction.query.filter_by(
        id=auction_id
    ).with_for_update().first()

    if auction is None:
        return {"error": "Auction not found"}, 404

    if auction.deleted_at is not None:
        return {"error": "Auction is already deleted"}, 400

    auction.deleted_at = datetime.now(timezone.utc)
    auction.deleted_by_id = current_user.id

    db.session.add(Notification(
        user_id=auction.seller_id,
        auction_id=auction.id,
        notification_type="auction_removed",
        message=f"Your auction {auction.title} has been removed."
    ))

    try:
        db.session.commit()
    except Exception:
        db.session.rollback()
        raise

    return {
        "message": "Auction deleted successfully",
        "auction_id": auction.id,
        "deleted_at": auction.deleted_at.isoformat(),
        "deleted_by_id": current_user.id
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


from flask import Blueprint
from flask_jwt_extended import jwt_required, get_jwt_identity
from sqlalchemy import select, desc

from ..extensions import db
from ..models import Notification


notifications_bp = Blueprint(
    "notifications",
    __name__,
    url_prefix="/api/notifications"
)


# Get notifications for the logged-in user
@notifications_bp.get("/")
@jwt_required()
def get_notifications():
    user_id = int(get_jwt_identity())

    statement = (
        select(Notification)
        .where(Notification.user_id == user_id)
        .order_by(
            desc(Notification.created_at),
            desc(Notification.id)
        )
    )

    notifications = db.session.execute(
        statement
    ).scalars().all()

    return {
        "total_notifications": len(notifications),
        "notifications": [
            {
                "id": notification.id,
                "auction_id": notification.auction_id,
                "bid_id": notification.bid_id,
                "type": notification.notification_type,
                "message": notification.message,
                "is_read": notification.is_read,
                "created_at": notification.created_at.isoformat()
            }
            for notification in notifications
        ]
    }, 200


# Mark a notification as read
@notifications_bp.patch("/<int:notification_id>/read")
@jwt_required()
def mark_notification_read(notification_id):
    user_id = int(get_jwt_identity())

    notification = db.session.execute(
        select(Notification).where(
            Notification.id == notification_id,
            Notification.user_id == user_id
        )
    ).scalar_one_or_none()

    if not notification:
        return {"error": "Notification not found"}, 404

    notification.is_read = True
    db.session.commit()

    return {
        "message": "Notification marked as read",
        "notification_id": notification.id,
        "is_read": notification.is_read
    }, 200


@notifications_bp.post("/read-all")
@jwt_required()
def mark_all_read():
    Notification.query.filter_by(user_id=int(get_jwt_identity()), is_read=False).update({"is_read": True})
    db.session.commit()
    return {"message": "All notifications marked as read"}


@notifications_bp.delete("/<int:notification_id>")
@jwt_required()
def delete_notification(notification_id):
    removed = Notification.query.filter_by(id=notification_id, user_id=int(get_jwt_identity())).delete()
    db.session.commit()
    if not removed:
        return {"error": "Notification not found"}, 404
    return {"message": "Notification deleted"}

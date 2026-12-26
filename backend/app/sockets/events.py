
from flask import request, session
from flask_socketio import join_room
from flask_jwt_extended import decode_token

from ..extensions import socketio, db
from ..models import User, Auction, RefreshToken


@socketio.on("connect")
def handle_connect(auth=None):
    """Authenticate Socket.IO connections using JWT."""

    token = auth.get("token") if isinstance(auth, dict) else None

    if not token:
        return False

    try:
        decoded_token = decode_token(token)
        user_id = int(decoded_token["sub"])

        user = db.session.get(User, user_id)

        if not user or not user.is_active:
            return False

        # Signed-out sessions must not connect.
        if not RefreshToken.query.filter_by(family=decoded_token.get("sid", ""), revoked_at=None).first():
            return False

        session["livebid_user_id"] = user_id

        # Automatically join the user's private notification room.
        join_room(f"user_{user_id}")

        return True

    except Exception:
        return False


@socketio.on("join_auction")
def handle_join_auction(data):
    """Allow authenticated users to join an auction room."""

    user_id = session.get("livebid_user_id")

    user = db.session.get(User, user_id) if user_id else None

    if not user or not user.is_active:
        return {"error": "Authentication required"}

    if not isinstance(data, dict):
        return {"error": "Invalid request"}

    auction_id = data.get("auction_id")

    if (
        not isinstance(auction_id, int)
        or isinstance(auction_id, bool)
        or auction_id <= 0
    ):
        return {"error": "Invalid auction ID"}

    auction = db.session.get(Auction, auction_id)

    if not auction:
        return {"error": "Auction not found"}

    join_room(f"auction_{auction_id}")

    return {
        "message": "Joined auction room",
        "auction_id": auction_id
    }

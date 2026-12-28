
from flask import session
from flask_socketio import join_room
from flask_jwt_extended import decode_token

from ..extensions import socketio, db
from ..models import User, Auction, RefreshToken


def disconnect_session_sockets(family):
    """Disconnect all sockets authenticated with a revoked session family."""
    room = f"session_{family}"

    participants = list(
        socketio.server.manager.get_participants("/", room)
    )

    for sid, _ in participants:
        socketio.server.disconnect(sid, namespace="/")


def disconnect_user_sockets(user_id):
    """Disconnect all sockets belonging to a user."""
    families = (
        db.session.query(RefreshToken.family)
        .filter_by(user_id=user_id)
        .distinct()
        .all()
    )

    for (family,) in families:
        disconnect_session_sockets(family)


@socketio.on("connect")
def handle_connect(auth=None):
    """Authenticate Socket.IO connections using JWT."""
    token = auth.get("token") if isinstance(auth, dict) else None

    if not token:
        return False

    try:
        decoded_token = decode_token(token)

        if decoded_token.get("type") != "access":
            return False

        user_id = int(decoded_token["sub"])
        family = decoded_token.get("sid")

        if not family:
            return False

        user = db.session.get(User, user_id)

        if not user or not user.is_active:
            return False

        if not RefreshToken.query.filter_by(
            family=family,
            user_id=user_id,
            revoked_at=None,
        ).first():
            return False

        session["livebid_user_id"] = user_id
        session["livebid_session_family"] = family

        join_room(f"user_{user_id}")
        join_room(f"session_{family}")

        return True

    except Exception:
        return False


@socketio.on("join_auction")
def handle_join_auction(data):
    """Allow authenticated users to join an auction room."""
    user_id = session.get("livebid_user_id")
    family = session.get("livebid_session_family")

    user = db.session.get(User, user_id) if user_id else None

    if (
        not user
        or not user.is_active
        or not family
        or not RefreshToken.query.filter_by(
            family=family,
            user_id=user_id,
            revoked_at=None,
        ).first()
    ):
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
        "auction_id": auction_id,
    }

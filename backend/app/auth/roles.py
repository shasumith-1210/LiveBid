from functools import wraps

from flask_jwt_extended import current_user


def seller_required(view):
    """Use below @jwt_required(). The role is read from the database, not the token."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user.role != "seller":
            return {"error": "A seller account is required"}, 403
        return view(*args, **kwargs)
    return wrapper

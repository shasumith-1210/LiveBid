from functools import wraps

from flask_jwt_extended import current_user


def seller_required(view):
    """Use below @jwt_required()."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user.role != "seller":
            return {"error": "A seller account is required"}, 403
        return view(*args, **kwargs)
    return wrapper


def admin_required(view):
    """Use below @jwt_required(). Admin role is checked against the database."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if current_user.role != "admin":
            return {"error": "Administrator access is required"}, 403
        return view(*args, **kwargs)
    return wrapper

from flask import jsonify
from flask_jwt_extended import verify_jwt_in_request, get_jwt_identity
from functools import wraps
from models.user import User


def login_required(fn):
    """
    Decorator to protect routes AND verify user still exists in Cloudinary.

    Usage:
        @app.route("/protected")
        @login_required
        def protected():
            ...
    """
    @wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            verify_jwt_in_request()
            user_id = get_jwt_identity()
            user    = User.find_by_id(user_id)

            if not user:
                return jsonify({"error": "User no longer exists"}), 401

        except Exception as e:
            return jsonify({"error": "Invalid or expired token", "details": str(e)}), 401

        return fn(*args, **kwargs)

    return wrapper


def handle_jwt_errors(jwt):
    """Register friendly JWT error responses. Call in app.py."""

    @jwt.expired_token_loader
    def expired(jwt_header, jwt_payload):
        return jsonify({"error": "Token expired. Please log in again."}), 401

    @jwt.invalid_token_loader
    def invalid(error):
        return jsonify({"error": "Invalid token. Please log in again."}), 401

    @jwt.unauthorized_loader
    def missing(error):
        return jsonify({"error": "No token provided. Please log in."}), 401

from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, jwt_required, get_jwt_identity
from models.user import User
from extensions import mongo
from bson import ObjectId

auth_bp = Blueprint("auth", __name__, url_prefix="/api/auth")


# ─── REGISTER ────────────────────────────────────────────────────────────────
@auth_bp.route("/register", methods=["POST"])
def register():
    data = request.get_json()

    if not data:
        return jsonify({"error": "No data provided"}), 400

    name     = data.get("name", "").strip()
    email    = data.get("email", "").strip()
    password = data.get("password", "")

    if not name or not email or not password:
        return jsonify({"error": "Name, email and password are required"}), 400

    if len(password) < 6:
        return jsonify({"error": "Password must be at least 6 characters"}), 400

    user = User.create(name, email, password)

    if user is None:
        return jsonify({"error": "Email is already registered"}), 409

    token = create_access_token(identity=str(user["_id"]))

    return jsonify({
        "message": "Account created successfully",
        "token": token,
        "user": User.safe_user(user)
    }), 201


# ─── LOGIN ───────────────────────────────────────────────────────────────────
@auth_bp.route("/login", methods=["POST"])
def login():
    data = request.get_json()

    if not data:
        return jsonify({"error": "No data provided"}), 400

    email    = data.get("email", "").strip()
    password = data.get("password", "")

    if not email or not password:
        return jsonify({"error": "Email and password are required"}), 400

    user = User.find_by_email(email)

    if not user or not User.check_password(user["password"], password):
        return jsonify({"error": "Invalid email or password"}), 401

    token = create_access_token(identity=str(user["_id"]))

    return jsonify({
        "message": "Login successful",
        "token": token,
        "user": User.safe_user(user)
    }), 200


# ─── GET CURRENT USER ────────────────────────────────────────────────────────
@auth_bp.route("/me", methods=["GET"])
@jwt_required()
def get_me():
    user_id = get_jwt_identity()
    user    = User.find_by_id(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    return jsonify({"user": User.safe_user(user)}), 200


# ─── LOGOUT ──────────────────────────────────────────────────────────────────
@auth_bp.route("/logout", methods=["POST"])
@jwt_required()
def logout():
    return jsonify({"message": "Logged out successfully"}), 200


# ─── UPDATE PROFILE ───────────────────────────────────────────────────────────
@auth_bp.route("/update", methods=["PUT"])
@jwt_required()
def update_profile():
    """
    PUT /api/auth/update
    Body: { "firstName": "...", "lastName": "...", "age": "...", "phone": "..." }
    """
    user_id = get_jwt_identity()
    data    = request.get_json()

    if not data:
        return jsonify({"error": "No data provided"}), 400

    first_name = data.get("firstName", "").strip()
    last_name  = data.get("lastName",  "").strip()
    age        = data.get("age",   "")
    phone      = data.get("phone", "").strip()

    # Build full name from first + last
    full_name = f"{first_name} {last_name}".strip()

    # Build update fields — only update non-empty values
    update_fields = {}
    if full_name:  update_fields["name"]  = full_name
    if age:        update_fields["age"]   = str(age)
    if phone:      update_fields["phone"] = phone

    if not update_fields:
        return jsonify({"error": "No fields to update"}), 400

    mongo.db.users.update_one(
        {"_id": ObjectId(user_id)},
        {"$set": update_fields}
    )

    # Return updated user
    updated_user = User.find_by_id(user_id)

    return jsonify({
        "message": "Profile updated successfully",
        "user": User.safe_user(updated_user)
    }), 200


# ─── CHANGE PASSWORD ─────────────────────────────────────────────────────────
@auth_bp.route("/change-password", methods=["POST"])
@jwt_required()
def change_password():
    """
    POST /api/auth/change-password
    Body: { "current_password": "...", "new_password": "..." }
    """
    user_id = get_jwt_identity()
    data    = request.get_json()

    if not data:
        return jsonify({"error": "No data provided"}), 400

    current_password = data.get("current_password", "")
    new_password     = data.get("new_password", "")

    if not current_password or not new_password:
        return jsonify({"error": "Current and new password are required"}), 400

    if len(new_password) < 6:
        return jsonify({"error": "New password must be at least 6 characters"}), 400

    user = User.find_by_id(user_id)

    if not user:
        return jsonify({"error": "User not found"}), 404

    if not User.check_password(user["password"], current_password):
        return jsonify({"error": "Current password is incorrect"}), 401

    User.update_password(user_id, new_password)

    return jsonify({"message": "Password changed successfully"}), 200


# ─── DELETE ACCOUNT ───────────────────────────────────────────────────────────
@auth_bp.route("/delete-account", methods=["DELETE"])
@jwt_required()
def delete_account():
    """
    DELETE /api/auth/delete-account
    Deletes user account and all associated predictions
    """
    user_id = get_jwt_identity()

    mongo.db.predictions.delete_many({"user_id": ObjectId(user_id)})
    mongo.db.users.delete_one({"_id": ObjectId(user_id)})

    return jsonify({"message": "Account deleted successfully"}), 200
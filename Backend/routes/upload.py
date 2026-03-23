from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
import cloudinary.uploader
from models.user import User

upload_bp = Blueprint("upload", __name__, url_prefix="/api/upload")

FOLDER_ROOT = "Pulmocare_app"
UPLOAD_FOLDERS = {
    "ctscan":   f"{FOLDER_ROOT}/CTscan",
    "xray":     f"{FOLDER_ROOT}/Xrays",
    "audio":    f"{FOLDER_ROOT}/Lungs Audio",
    "profile":  f"{FOLDER_ROOT}/Users/profiles",
}


# ─── UPLOAD CT SCAN ──────────────────────────────────────────────────────────
@upload_bp.route("/ctscan", methods=["POST"])
@jwt_required()
def upload_ctscan():
    return _upload_file(request, UPLOAD_FOLDERS["ctscan"], "image")


# ─── UPLOAD X-RAY ────────────────────────────────────────────────────────────
@upload_bp.route("/xray", methods=["POST"])
@jwt_required()
def upload_xray():
    return _upload_file(request, UPLOAD_FOLDERS["xray"], "image")


# ─── UPLOAD AUDIO ────────────────────────────────────────────────────────────
@upload_bp.route("/audio", methods=["POST"])
@jwt_required()
def upload_audio():
    return _upload_file(request, UPLOAD_FOLDERS["audio"], "raw")


# ─── UPLOAD PROFILE PICTURE ──────────────────────────────────────────────────
@upload_bp.route("/profile-picture", methods=["POST"])
@jwt_required()
def upload_profile_picture():
    user_id = get_jwt_identity()

    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    try:
        result = cloudinary.uploader.upload(
            file,
            folder=UPLOAD_FOLDERS["profile"],
            public_id=f"user_{user_id}",
            overwrite=True,
            resource_type="image",
            transformation=[{"width": 400, "height": 400, "crop": "fill", "gravity": "face"}]
        )
        image_url = result["secure_url"]
        User.update_profile_image(user_id, image_url)
        return jsonify({"message": "Profile picture updated", "url": image_url}), 200

    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500


# ─── DELETE FILE ─────────────────────────────────────────────────────────────
@upload_bp.route("/delete", methods=["DELETE"])
@jwt_required()
def delete_file():
    data = request.get_json()
    if not data or "public_id" not in data:
        return jsonify({"error": "public_id is required"}), 400

    resource_type = data.get("resource_type", "image")

    try:
        result = cloudinary.uploader.destroy(data["public_id"], resource_type=resource_type)
        if result.get("result") == "ok":
            return jsonify({"message": "File deleted"}), 200
        return jsonify({"error": "Could not delete file"}), 400
    except Exception as e:
        return jsonify({"error": f"Delete failed: {str(e)}"}), 500


# ─── HELPER ──────────────────────────────────────────────────────────────────
def _upload_file(req, folder: str, resource_type: str):
    if "file" not in req.files:
        return jsonify({"error": "No file provided"}), 400

    file = req.files["file"]
    if file.filename == "":
        return jsonify({"error": "No file selected"}), 400

    try:
        result = cloudinary.uploader.upload(file, folder=folder, resource_type=resource_type)
        return jsonify({
            "message": "Upload successful",
            "url":       result["secure_url"],
            "public_id": result["public_id"],
        }), 200
    except Exception as e:
        return jsonify({"error": f"Upload failed: {str(e)}"}), 500
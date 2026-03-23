import cloudinary.uploader
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from extensions import mongo
from datetime import datetime, timezone

doctors_bp = Blueprint("doctors", __name__, url_prefix="/api/doctors")

FOLDER_DOCTORS = "Pulmocare_app/Doctors"


# ─── GET APPROVED DOCTORS ─────────────────────────────────────────────────────
@doctors_bp.route("/", methods=["GET"])
def get_doctors():
    """GET /api/doctors/ — Returns only approved doctors"""
    doctors = list(mongo.db.doctors.find(
        {"status": "approved"},
        sort=[("created_at", -1)]
    ))
    for d in doctors:
        d["_id"] = str(d["_id"])
    return jsonify({"doctors": doctors}), 200


# ─── REGISTER NEW DOCTOR ──────────────────────────────────────────────────────
@doctors_bp.route("/register", methods=["POST"])
def register_doctor():
    """
    POST /api/doctors/register
    Form fields: name, specialty, hospital, address, phone, experience, available, license_number
    File: photo (optional)
    """
    name           = request.form.get("name", "").strip()
    specialty      = request.form.get("specialty", "").strip()
    hospital       = request.form.get("hospital", "").strip()
    address        = request.form.get("address", "").strip()
    phone          = request.form.get("phone", "").strip()
    experience     = request.form.get("experience", "").strip()
    available      = request.form.get("available", "").strip()
    license_number = request.form.get("license_number", "").strip()

    # Validate required fields
    if not all([name, specialty, hospital, phone, experience, license_number]):
        return jsonify({"error": "All fields are required"}), 400

    # Check if license already registered
    existing = mongo.db.doctors.find_one({"license_number": license_number})
    if existing:
        return jsonify({"error": "A doctor with this license number is already registered"}), 409

    # Upload photo to Cloudinary if provided
    photo_url = None
    if "photo" in request.files and request.files["photo"].filename != "":
        try:
            result = cloudinary.uploader.upload(
                request.files["photo"],
                folder=FOLDER_DOCTORS,
                transformation=[{"width": 400, "height": 400, "crop": "fill", "gravity": "face"}]
            )
            photo_url = result.get("secure_url")
        except Exception as e:
            return jsonify({"error": f"Photo upload failed: {str(e)}"}), 500

    # Save to MongoDB with status pending
    doctor_doc = {
        "name":           name,
        "specialty":      specialty,
        "hospital":       hospital,
        "address":        address,
        "phone":          phone,
        "experience":     experience,
        "available":      available,
        "license_number": license_number,
        "photo_url":      photo_url,
        "status":         "pending",   # ← change to "approved" in MongoDB Atlas to approve
        "rating":         0.0,
        "reviews":        0,
        "created_at":     datetime.now(timezone.utc)
    }

    mongo.db.doctors.insert_one(doctor_doc)

    return jsonify({
        "message": "Registration submitted successfully! Your profile will be reviewed and approved within 24-48 hours.",
        "status": "pending"
    }), 201
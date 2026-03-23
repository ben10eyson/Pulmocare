import os
import json
import tempfile
import cloudinary.uploader
import numpy as np
import importlib
import importlib.util
import pathlib
import concurrent.futures
from datetime import datetime, timezone
from bson import ObjectId
from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from extensions import mongo

# ── Load fusion model using relative path ────────────────────────────────────
# Goes: routes/ → Backend/ → project root/ → Machine_learning/
ML_PATH = pathlib.Path(__file__).resolve().parent.parent.parent / "Machine_learning" / "predict_fusion.py"

spec   = importlib.util.spec_from_file_location("fusion_model", str(ML_PATH))
fusion = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fusion)

prepare_xray            = fusion.prepare_xray
prepare_ct              = fusion.prepare_ct
prepare_audio           = fusion.prepare_audio
prepare_questionnaire   = fusion.prepare_questionnaire
safe_multimodal_predict = fusion.safe_multimodal_predict

predict_bp = Blueprint("predict", __name__, url_prefix="/api/predict")

FOLDER_XRAY  = "Pulmocare_app/Xrays"
FOLDER_CT    = "Pulmocare_app/CTscan"
FOLDER_AUDIO = "Pulmocare_app/Lungs Audio"

# ── Questionnaire keys matching model feature order ───────────────────────────
QUEST_KEYS = [
    "age",               # question 0
    "gender",            # question 1
    "bmi",               # question 2
    "height",            # question 3
    "heart_failure",     # question 4
    "smoking_status",    # question 5
    "pack_history",      # question 6
    "vaccination",       # question 7
    "depression",        # question 8
    "temperature",       # question 9
    "respiratory_rate",  # question 10
    "heart_rate",        # question 11
    "oxygen_saturation", # question 12
    "sputum",            # question 13
]


# ─── MAIN PREDICT ENDPOINT ───────────────────────────────────────────────────
@predict_bp.route("/", methods=["POST"])
@jwt_required()
def predict():
    user_id = get_jwt_identity()

    has_xray  = "xray"  in request.files and request.files["xray"].filename  != ""
    has_ct    = "ct"    in request.files and request.files["ct"].filename    != ""
    has_audio = "audio" in request.files and request.files["audio"].filename != ""
    has_quest = "questionnaire" in request.form

    if not any([has_xray, has_ct, has_audio, has_quest]):
        return jsonify({"error": "At least one input is required"}), 400

    uploaded_urls = {}
    temp_files    = []

    try:
        xray_path  = None
        ct_path    = None
        audio_path = None
        quest_data = None

        # ── Patient info (optional) ───────────────────────────────────────
        patient_name  = request.form.get("patient_name",  "").strip() or None
        patient_age   = request.form.get("patient_age",   "").strip() or None
        patient_phone = request.form.get("patient_phone", "").strip() or None

        # ── Step 1: Save files to temp disk ───────────────────────────────
        if has_xray:
            xray_path = _save_temp(request.files["xray"], ".jpg")
            temp_files.append(xray_path)

        if has_ct:
            ct_path = _save_temp(request.files["ct"], ".jpg")
            temp_files.append(ct_path)

        if has_audio:
            audio_path = _save_temp(request.files["audio"], ".wav")
            temp_files.append(audio_path)

        if has_quest:
            try:
                quest_data = json.loads(request.form["questionnaire"])
                if len(quest_data) != 14:
                    return jsonify({"error": "Questionnaire must have exactly 14 values"}), 400
            except Exception:
                return jsonify({"error": "Invalid questionnaire format"}), 400

        # ── Step 2: Preprocess inputs ─────────────────────────────────────
        xray  = prepare_xray(xray_path)           if xray_path  else None
        ct    = prepare_ct(ct_path)               if ct_path    else None
        audio = prepare_audio(audio_path)         if audio_path else None
        quest = prepare_questionnaire(quest_data) if quest_data else None

        # ── Step 3: Run AI prediction BEFORE upload (faster response) ─────
        output = safe_multimodal_predict(xray=xray, ct=ct, audio=audio, quest=quest)

        if not output["success"]:
            return jsonify({"error": output["error"]}), 500

        result = output["result"]

        # ── Step 4: Upload to Cloudinary in PARALLEL ──────────────────────
        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as executor:
            futures = {}

            if has_xray:
                futures["xray_url"] = executor.submit(
                    _upload_cloudinary, request.files["xray"], FOLDER_XRAY, "image"
                )
            if has_ct:
                futures["ct_url"] = executor.submit(
                    _upload_cloudinary, request.files["ct"], FOLDER_CT, "image"
                )
            if has_audio:
                futures["audio_url"] = executor.submit(
                    _upload_cloudinary, request.files["audio"], FOLDER_AUDIO, "raw"
                )

            for key, future in futures.items():
                try:
                    url = future.result(timeout=30)
                    if url:
                        uploaded_urls[key] = url
                except Exception:
                    pass

        # ── Step 5: Build questionnaire dict ──────────────────────────────
        quest_fields = dict(zip(QUEST_KEYS, quest_data)) if quest_data else None

        # ── Step 6: Save to MongoDB ───────────────────────────────────────
        prediction_doc = {
            "user_id":        ObjectId(user_id),
            "patient_name":   patient_name,
            "patient_age":    patient_age,
            "patient_phone":  patient_phone,
            "disease":        result["Disease"],
            "confidence":     result["Max_Confidence"],
            "copd_stage":     result.get("COPD_GOLD_Stage"),
            "confidence_vector": {
                "COPD":      result["Confidence_Vector"][0],
                "NORMAL":    result["Confidence_Vector"][1],
                "PNEUMONIA": result["Confidence_Vector"][2],
            },
            "modalities_used": result["Used_Modalities"],
            "questionnaire":   quest_fields,
            "xray_url":        uploaded_urls.get("xray_url"),
            "ct_url":          uploaded_urls.get("ct_url"),
            "audio_url":       uploaded_urls.get("audio_url"),
            "created_at":      datetime.now(timezone.utc)
        }

        inserted = mongo.db.predictions.insert_one(prediction_doc)

        return jsonify({
            "prediction_id":    str(inserted.inserted_id),
            "disease":          result["Disease"],
            "confidence":       result["Max_Confidence"],
            "copd_stage":       result.get("COPD_GOLD_Stage"),
            "confidence_vector": prediction_doc["confidence_vector"],
            "modalities_used":  result["Used_Modalities"],
            "uploaded_files":   uploaded_urls,
            "patient_name":     patient_name,
            "patient_age":      patient_age,
            "patient_phone":    patient_phone,
            "saved":            True
        }), 200

    except Exception as e:
        return jsonify({"error": f"Prediction failed: {str(e)}"}), 500

    finally:
        for path in temp_files:
            try:
                os.remove(path)
            except:
                pass


# ─── GET PREDICTION HISTORY ───────────────────────────────────────────────────
@predict_bp.route("/history", methods=["GET"])
@jwt_required()
def get_history():
    user_id = get_jwt_identity()

    predictions = list(mongo.db.predictions.find(
        {"user_id": ObjectId(user_id)},
        sort=[("created_at", -1)]
    ))

    for p in predictions:
        p["_id"]        = str(p["_id"])
        p["user_id"]    = str(p["user_id"])
        p["created_at"] = str(p["created_at"])

    return jsonify({"predictions": predictions, "count": len(predictions)}), 200


# ─── CLEAR HISTORY ────────────────────────────────────────────────────────────
@predict_bp.route("/history/clear", methods=["DELETE"])
@jwt_required()
def clear_history():
    user_id = get_jwt_identity()
    result  = mongo.db.predictions.delete_many({"user_id": ObjectId(user_id)})
    return jsonify({
        "message": "History cleared successfully",
        "deleted": result.deleted_count
    }), 200


# ─── GET SINGLE PREDICTION ────────────────────────────────────────────────────
@predict_bp.route("/<prediction_id>", methods=["GET"])
@jwt_required()
def get_one(prediction_id):
    user_id = get_jwt_identity()

    try:
        pred = mongo.db.predictions.find_one({"_id": ObjectId(prediction_id)})
    except Exception:
        return jsonify({"error": "Invalid prediction ID"}), 400

    if not pred:
        return jsonify({"error": "Prediction not found"}), 404

    if str(pred["user_id"]) != user_id:
        return jsonify({"error": "Unauthorized"}), 403

    pred["_id"]        = str(pred["_id"])
    pred["user_id"]    = str(pred["user_id"])
    pred["created_at"] = str(pred["created_at"])

    return jsonify({"prediction": pred}), 200


# ─── HELPERS ──────────────────────────────────────────────────────────────────
def _save_temp(file_storage, suffix=".tmp") -> str:
    file_storage.seek(0)
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=suffix)
    tmp.write(file_storage.read())
    tmp.close()
    file_storage.seek(0)
    return tmp.name


def _upload_cloudinary(file_storage, folder: str, resource_type: str):
    try:
        file_storage.seek(0)
        result = cloudinary.uploader.upload(
            file_storage,
            folder=folder,
            resource_type=resource_type
        )
        return result.get("secure_url")
    except Exception:
        return None
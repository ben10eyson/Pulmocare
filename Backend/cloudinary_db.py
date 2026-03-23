import json
import uuid
import requests
import cloudinary
import cloudinary.uploader
import cloudinary.api
from io import BytesIO

FOLDER_ROOT         = "Pulmocare_app"
FOLDER_USERS        = f"{FOLDER_ROOT}/Users"
FOLDER_CTSCAN       = f"{FOLDER_ROOT}/CTscan"
FOLDER_XRAYS        = f"{FOLDER_ROOT}/Xrays"
FOLDER_LUNGS_AUDIO  = f"{FOLDER_ROOT}/Lungs Audio"
FOLDER_QUESTIONAIRE = f"{FOLDER_ROOT}/Questionaire"
EMAIL_INDEX_ID      = f"{FOLDER_USERS}/email_index"

def _upload_json(data: dict, public_id: str) -> bool:
    json_bytes = json.dumps(data, default=str).encode("utf-8")
    file_obj   = BytesIO(json_bytes)
    parts    = public_id.rsplit("/", 1)
    folder   = parts[0] if len(parts) > 1 else ""
    filename = parts[1] if len(parts) > 1 else parts[0]
    result = cloudinary.uploader.upload(
        file_obj,
        public_id=filename,
        folder=folder,
        resource_type="raw",
        overwrite=True,
        format="json"
    )
    return result.get("public_id") is not None

def _fetch_json(public_id: str) -> dict | None:
    try:
        url  = cloudinary.utils.cloudinary_url(f"{public_id}.json", resource_type="raw")[0]
        resp = requests.get(url, timeout=10)
        if resp.status_code == 200:
            return resp.json()
        return None
    except Exception:
        return None

def _delete_json(public_id: str) -> bool:
    try:
        result = cloudinary.uploader.destroy(f"{public_id}.json", resource_type="raw")
        return result.get("result") == "ok"
    except Exception:
        return False

def _list_folder(folder: str) -> list[str]:
    try:
        result = cloudinary.api.resources(
            type="upload",
            resource_type="raw",
            prefix=folder + "/",
            max_results=500
        )
        return [r["public_id"] for r in result.get("resources", [])]
    except Exception:
        return []

def _get_email_index() -> dict:
    data = _fetch_json(EMAIL_INDEX_ID)
    return data if data else {}

def _save_email_index(index: dict) -> bool:
    return _upload_json(index, EMAIL_INDEX_ID)

def _add_to_email_index(email: str, user_id: str) -> bool:
    index = _get_email_index()
    index[email.lower().strip()] = user_id
    return _save_email_index(index)

def _remove_from_email_index(email: str) -> bool:
    index = _get_email_index()
    index.pop(email.lower().strip(), None)
    return _save_email_index(index)

def create_user(data: dict) -> dict | None:
    user_id = str(uuid.uuid4())
    user = {
        "id": user_id,
        "name": data["name"],
        "email": data["email"].lower().strip(),
        "password": data["password"],
        "profile_image": None,
        "created_at": str(__import__("datetime").datetime.utcnow())
    }
    success = _upload_json(user, f"{FOLDER_USERS}/{user_id}")
    if not success:
        return None
    _add_to_email_index(user["email"], user_id)
    return user

def get_user_by_id(user_id: str) -> dict | None:
    return _fetch_json(f"{FOLDER_USERS}/{user_id}")

def get_user_by_email(email: str) -> dict | None:
    index   = _get_email_index()
    user_id = index.get(email.lower().strip())
    if not user_id:
        return None
    return get_user_by_id(user_id)

def update_user(user_id: str, updates: dict) -> dict | None:
    user = get_user_by_id(user_id)
    if not user:
        return None
    user.update(updates)
    _upload_json(user, f"{FOLDER_USERS}/{user_id}")
    return user

def email_exists(email: str) -> bool:
    index = _get_email_index()
    return email.lower().strip() in index

def save_prediction(user_id: str, input_data, result, image_url: str = None, prediction_type: str = "Questionaire") -> dict:
    prediction_id = str(uuid.uuid4())
    folder_map = {
        "CTscan":       FOLDER_CTSCAN,
        "Xrays":        FOLDER_XRAYS,
        "Questionaire": FOLDER_QUESTIONAIRE,
        "Lungs Audio":  FOLDER_LUNGS_AUDIO,
    }
    folder = folder_map.get(prediction_type, FOLDER_QUESTIONAIRE)
    prediction = {
        "id":         prediction_id,
        "user_id":    user_id,
        "type":       prediction_type,
        "input":      input_data,
        "result":     result,
        "image_url":  image_url,
        "created_at": str(__import__("datetime").datetime.utcnow())
    }
    _upload_json(prediction, f"{folder}/{prediction_id}")
    return prediction

def get_prediction(prediction_id: str, prediction_type: str = "Questionaire") -> dict | None:
    folder_map = {
        "CTscan":       FOLDER_CTSCAN,
        "Xrays":        FOLDER_XRAYS,
        "Questionaire": FOLDER_QUESTIONAIRE,
        "Lungs Audio":  FOLDER_LUNGS_AUDIO,
    }
    folder = folder_map.get(prediction_type, FOLDER_QUESTIONAIRE)
    return _fetch_json(f"{folder}/{prediction_id}")

def get_user_predictions(user_id: str, prediction_type: str = None) -> list[dict]:
    if prediction_type:
        folder_map = {
            "CTscan":       FOLDER_CTSCAN,
            "Xrays":        FOLDER_XRAYS,
            "Questionaire": FOLDER_QUESTIONAIRE,
            "Lungs Audio":  FOLDER_LUNGS_AUDIO,
        }
        folders = [folder_map[prediction_type]] if prediction_type in folder_map else []
    else:
        folders = [FOLDER_CTSCAN, FOLDER_XRAYS, FOLDER_QUESTIONAIRE, FOLDER_LUNGS_AUDIO]

    predictions = []
    for folder in folders:
        all_ids = _list_folder(folder)
        for public_id in all_ids:
            clean_id = public_id.replace(".json", "")
            data     = _fetch_json(clean_id)
            if data and data.get("user_id") == user_id:
                predictions.append(data)

    predictions.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return predictions
import os
import warnings

# ── Suppress TensorFlow logs + enable YAMNet cache ───────────────────────────
os.environ["TFHUB_CACHE_DIR"]      = os.path.join(os.path.dirname(__file__), "yamnet_cache")
os.environ["TF_CPP_MIN_LOG_LEVEL"] = "3"
os.environ["TF_ENABLE_ONEDNN_OPTS"] = "0"
warnings.filterwarnings("ignore")

import torch
import torch.nn as nn
import torchvision.models as models
import numpy as np
import joblib
import librosa
import tensorflow_hub as hub
import tf_keras
from tf_keras.models import load_model
from tf_keras.preprocessing import image
from tensorflow.keras.applications.efficientnet import preprocess_input as efficientnet_preprocess

# -------------------------------------------------
# Configuration
# -------------------------------------------------

BASE_DIR  = os.path.dirname(__file__)
XRAY_DIR  = os.path.join(BASE_DIR, "Xray")
CT_DIR    = os.path.join(BASE_DIR, "CT scan")
AUDIO_DIR = os.path.join(BASE_DIR, "Audio")
QUEST_DIR = os.path.join(BASE_DIR, "Questionaire")

device = torch.device("cuda" if torch.cuda.is_available() else "cpu")

ALLOWED_IMAGE = {"jpg", "jpeg", "png"}
ALLOWED_AUDIO = {"wav"}
MAX_FILE_SIZE = 15 * 1024 * 1024
labels        = ["COPD", "NORMAL", "PNEUMONIA"]
UNKNOWN_LABEL = "UNKNOWN_DISEASE"

FUSION_THRESHOLD = 0.40

MODALITY_WEIGHTS = {
    "Xray":          1.2,
    "CT":            1.2,
    "Audio":         0.8,
    "Questionnaire": 1.5,  # highest — always present
}

# -------------------------------------------------
# Load Models
# -------------------------------------------------

print("Loading models...")

breathing_model = joblib.load(os.path.join(AUDIO_DIR, "breathing_rf_model.joblib"))
print("Audio model loaded")

quest_model = joblib.load(os.path.join(QUEST_DIR, "model.pkl"))
print("Questionnaire model loaded")

ct_model = load_model(os.path.join(CT_DIR, "ct_efficientnet_model.h5"))
print("CT model loaded")

xray_model = models.resnet18(weights=None)
xray_model.fc = nn.Linear(xray_model.fc.in_features, 3)
xray_model.load_state_dict(
    torch.load(os.path.join(XRAY_DIR, "xray_model.pth"), map_location=device)
)
xray_model = xray_model.to(device)
xray_model.eval()
print("Xray model loaded")

print("Loading YAMNet for audio features...")
yamnet_model = hub.load("https://tfhub.dev/google/yamnet/1")
print("All models loaded successfully")


# -------------------------------------------------
# File Validation
# -------------------------------------------------

def validate_file(path, allowed_ext):
    if path is None:
        return False, "File not provided"
    if not os.path.exists(path):
        return False, "File not found"
    if os.path.getsize(path) > MAX_FILE_SIZE:
        return False, "File too large"
    ext = path.split(".")[-1].lower()
    if ext not in allowed_ext:
        return False, f"Invalid file type: .{ext}"
    return True, None


# -------------------------------------------------
# Preprocessing
# -------------------------------------------------

def prepare_xray(path):
    valid, err = validate_file(path, ALLOWED_IMAGE)
    if not valid:
        raise ValueError(f"Xray Error: {err}")
    try:
        from PIL import Image as PILImage
        import torchvision.transforms as T

        transform = T.Compose([
            T.Resize((224, 224)),
            T.Grayscale(num_output_channels=3),
            T.ToTensor(),
            T.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225])
        ])

        img    = PILImage.open(path).convert("RGB")
        tensor = transform(img).unsqueeze(0).to(device)
        return tensor
    except Exception as e:
        raise ValueError(f"Invalid or corrupted X-ray image: {e}")


def prepare_ct(path):
    valid, err = validate_file(path, ALLOWED_IMAGE)
    if not valid:
        raise ValueError(f"CT Error: {err}")
    try:
        img = image.load_img(path, target_size=(224, 224))
        arr = image.img_to_array(img)
        arr = efficientnet_preprocess(arr)
        return np.expand_dims(arr, axis=0)
    except Exception as e:
        raise ValueError(f"Invalid CT image: {e}")


def prepare_audio(path):
    valid, err = validate_file(path, ALLOWED_AUDIO)
    if not valid:
        raise ValueError(f"Audio Error: {err}")
    try:
        y, sr = librosa.load(path, sr=16000)
        y     = y.astype(np.float32)
        _, emb, _ = yamnet_model(y)
        feature   = np.mean(emb.numpy(), axis=0)
        return feature.reshape(1, -1)
    except Exception as e:
        raise ValueError(f"Invalid or corrupted audio file: {e}")


def prepare_questionnaire(data):
    return np.array(data).reshape(1, -1)


# -------------------------------------------------
# Individual Predictions
# -------------------------------------------------

def predict_xray(x):
    with torch.no_grad():
        out   = xray_model(x)
        probs = torch.softmax(out, dim=1)
    return probs.cpu().numpy().squeeze()


def predict_ct(x):
    probs = ct_model.predict(x, verbose=0)
    return np.squeeze(probs)


def predict_audio(x):
    probs = breathing_model.predict_proba(x)
    return np.squeeze(probs)


def predict_questionnaire(x):
    data = x[0]
    age              = data[0]   # age
    smoking_status   = data[5]   # smoking_status
    pack_history     = data[6]   # pack_history
    oxygen_sat       = data[12]  # oxygen_saturation
    respiratory_rate = data[10]  # respiratory_rate
    heart_failure    = data[4]   # heart_failure
    # Rule-based normal detection
    is_normal = (
        smoking_status == 0 and
        pack_history == 0 and
        oxygen_sat >= 0.95 and
        heart_failure == 0 and
        respiratory_rate <= 20
    )

    if is_normal:
        return np.array([0.05, 0.90, 0.05]), np.array([0.05, 0.0, 0.0, 0.0])

    # Risk scoring
    risk_score = 0.0

    if smoking_status == 2:      risk_score += 0.35
    elif smoking_status == 1:    risk_score += 0.20

    if pack_history > 20:        risk_score += 0.25
    elif pack_history > 10:      risk_score += 0.15
    elif pack_history > 0:       risk_score += 0.05

    if oxygen_sat < 0.90:        risk_score += 0.20
    elif oxygen_sat < 0.95:      risk_score += 0.10

    if heart_failure == 1:       risk_score += 0.10

    if respiratory_rate > 25:    risk_score += 0.10
    elif respiratory_rate > 20:  risk_score += 0.05

    if age > 65:                 risk_score += 0.10
    elif age > 50:               risk_score += 0.05

    risk_score = min(risk_score, 0.95)

    gold_probs = np.squeeze(quest_model.predict_proba(x))
    model_copd = float(np.sum(gold_probs))
    copd_prob  = min(0.6 * risk_score + 0.4 * model_copd, 0.95)

    disease_probs = np.array([copd_prob, 1.0 - copd_prob, 0.0])
    return disease_probs, gold_probs


# -------------------------------------------------
# Fusion Model
# -------------------------------------------------

def multimodal_predict(xray=None, ct=None, audio=None, quest=None):
    probs_list      = []
    weights         = []
    used_modalities = []
    gold_probs      = None

    # Count extra modalities (questionnaire always compulsory)
    extra_modalities = sum([
        xray  is not None,
        ct    is not None,
        audio is not None,
    ])

    if extra_modalities == 0:
        thresholds = {
            "Xray":          0.40,
            "CT":            0.30,
            "Audio":         0.40,
            "Questionnaire": 0.30,
        }
    elif extra_modalities == 1:
        thresholds = {
            "Xray":          0.45,
            "CT":            0.35,
            "Audio":         0.45,
            "Questionnaire": 0.35,
        }
    else:
        thresholds = {
            "Xray":          0.55,
            "CT":            0.40,
            "Audio":         0.55,
            "Questionnaire": 0.40,
        }

    def add_modality(name, probs):
        confidence = float(np.max(probs))
        threshold  = thresholds.get(name, 0.40)
        if confidence < threshold:
            print(f"[Fusion] {name} skipped — confidence {confidence:.2f} < {threshold}")
            return
        weight = MODALITY_WEIGHTS.get(name, 1.0) * confidence
        probs_list.append(probs)
        weights.append(weight)
        used_modalities.append(name)
        print(f"[Fusion] {name} included — confidence {confidence:.2f}")

    if xray is not None:
        try:
            add_modality("Xray", predict_xray(xray))
        except Exception as e:
            print(f"[Fusion] Xray failed: {e}")

    if ct is not None:
        try:
            add_modality("CT", predict_ct(ct))
        except Exception as e:
            print(f"[Fusion] CT failed: {e}")

    if audio is not None:
        try:
            add_modality("Audio", predict_audio(audio))
        except Exception as e:
            print(f"[Fusion] Audio failed: {e}")

    if quest is not None:
        try:
            q_probs, gold_probs = predict_questionnaire(quest)
            add_modality("Questionnaire", q_probs)
        except Exception as e:
            print(f"[Fusion] Questionnaire failed: {e}")

    if len(probs_list) == 0:
        raise ValueError(
            "No modality had sufficient confidence. "
            "Please provide clearer images/audio or fill the questionnaire."
        )

    probs_array = np.vstack(probs_list)
    weights_arr = np.array(weights).reshape(-1, 1)
    final_prob  = np.sum(probs_array * weights_arr, axis=0) / np.sum(weights_arr)
    final_prob  = np.clip(final_prob, 0, 1)
    final_prob  = final_prob / final_prob.sum()

    confidence  = float(np.max(final_prob))
    final_class = int(np.argmax(final_prob))

    predicted_label = labels[final_class] if confidence >= FUSION_THRESHOLD else UNKNOWN_LABEL

    result = {
        "Disease":           predicted_label,
        "Confidence_Vector": final_prob.tolist(),
        "Max_Confidence":    confidence,
        "Used_Modalities":   used_modalities
    }

    if predicted_label == "COPD" and gold_probs is not None:
        gold_stage                = int(np.argmax(gold_probs)) + 1
        result["COPD_GOLD_Stage"] = f"GOLD {gold_stage}"
        result["GOLD_Confidence"] = gold_probs.tolist()

    return result


# -------------------------------------------------
# Safe Wrapper for Flask
# -------------------------------------------------

def safe_multimodal_predict(xray=None, ct=None, audio=None, quest=None):
    try:
        result = multimodal_predict(xray=xray, ct=ct, audio=audio, quest=quest)
        return {"success": True, "result": result}
    except Exception as e:
        return {"success": False, "error": str(e)}


# -------------------------------------------------
# Test
# -------------------------------------------------

if __name__ == "__main__":
    print("\nRunning Fusion Model Test...\n")
    try:
        xray_path  = os.path.join(XRAY_DIR, "copd.png")
        audio_path = os.path.join(AUDIO_DIR, "COPD 5.wav")
        quest_data = [65, 1, 1, 1.75, 0, 2, 15, 1, 0, 0, 18, 1, 0.95, 1]

        xray  = prepare_xray(xray_path)   if os.path.exists(xray_path)  else None
        audio = prepare_audio(audio_path) if os.path.exists(audio_path) else None
        quest = prepare_questionnaire(quest_data)

        result = multimodal_predict(xray=xray, audio=audio, quest=quest)

        print("\nPrediction Result:")
        print("-------------------")
        print("Disease:    ", result["Disease"])
        print("Confidence: ", round(result["Max_Confidence"] * 100, 2), "%")
        print("Modalities: ", result["Used_Modalities"])
        if "COPD_GOLD_Stage" in result:
            print("COPD Stage: ", result["COPD_GOLD_Stage"])

    except Exception as e:
        print("\nError:", e)
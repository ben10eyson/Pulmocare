import numpy as np
import librosa
import tensorflow_hub as hub
import joblib
import os

# ===========================
# CONFIGURATION
# ===========================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

ALLOWED_EXTENSIONS = {"wav", "mp3", "ogg"}

MAX_AUDIO_SIZE = 15 * 1024 * 1024  # 15 MB

MIN_DURATION = 2   # seconds
MAX_DURATION = 15  # seconds

SR = 16000


# ===========================
# LOAD MODELS (ONLY ONCE)
# ===========================

model = joblib.load(os.path.join(BASE_DIR, "breathing_rf_model.joblib"))

yamnet_model = hub.load("https://tfhub.dev/google/yamnet/1")

label_map = {
    0: "COPD",
    1: "Normal",
    2: "Pneumonia"
}


# ===========================
# FILE VALIDATION
# ===========================

def allowed_file(filename):

    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_file(file_path):

    # Check file size
    size = os.path.getsize(file_path)

    if size > MAX_AUDIO_SIZE:
        raise ValueError("Audio file exceeds 15MB limit")

    # Check format
    ext = file_path.rsplit(".", 1)[1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError("Unsupported audio format. Allowed: wav, mp3, ogg")


# ===========================
# FEATURE EXTRACTION
# ===========================

def extract_features(file_path):

    waveform, _ = librosa.load(file_path, sr=SR)

    # Duration validation
    duration = len(waveform) / SR

    if duration < MIN_DURATION:
        raise ValueError("Audio too short. Minimum duration is 2 seconds")

    if duration > MAX_DURATION:
        raise ValueError("Audio too long. Maximum duration is 15 seconds")

    waveform = waveform.astype(np.float32)

    scores, embeddings, spectrogram = yamnet_model(waveform)

    feature_vector = np.mean(embeddings.numpy(), axis=0)

    return feature_vector.reshape(1, -1)


# ===========================
# PREDICTION FUNCTION
# ===========================

def predict_audio(file_path):

    try:

        validate_file(file_path)

        features = extract_features(file_path)

        pred = model.predict(features)[0]

        probs = model.predict_proba(features)[0]

        return {
            "prediction": label_map[int(pred)],
            "confidence": float(max(probs)),
            "probabilities": [float(p) for p in probs]
        }

    except Exception as e:

        return {
            "error": str(e)
        }


# ===========================
# DEBUG TEST
# ===========================

if __name__ == "__main__":

    test_file = "COPD 5.wav"  # Replace with test file path

    result = predict_audio(test_file)

    print("\nPrediction Result")
    print("-----------------")
    print(result)
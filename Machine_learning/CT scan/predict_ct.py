import os
import numpy as np
import tensorflow as tf
from tensorflow.keras.preprocessing import image
from tensorflow.keras.applications.efficientnet import preprocess_input

# ===============================
# CONFIG
# ===============================

MODEL_PATH = "ct_efficientnet_model.h5"

IMG_SIZE = 224

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

MAX_FILE_SIZE_MB = 15

# ===============================
# LOAD MODEL (only once)
# ===============================

model = tf.keras.models.load_model(MODEL_PATH)

label_map = {
    0: "COPD",
    1: "Normal",
    2: "Pneumonia"
}

# ===============================
# VALIDATION FUNCTIONS
# ===============================

def allowed_file(filename):

    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def validate_file(file_path):

    if not os.path.exists(file_path):
        return False, "File not found"

    file_size = os.path.getsize(file_path) / (1024 * 1024)

    if file_size > MAX_FILE_SIZE_MB:
        return False, "File exceeds 15MB limit"

    ext = file_path.split(".")[-1].lower()

    if ext not in ALLOWED_EXTENSIONS:
        return False, "Invalid file format. Use JPG, JPEG, or PNG"

    return True, "Valid"

# ===============================
# PREPROCESS IMAGE
# ===============================

def preprocess_ct(image_path):

    img = image.load_img(image_path, target_size=(IMG_SIZE, IMG_SIZE))

    img_array = image.img_to_array(img)

    img_array = np.expand_dims(img_array, axis=0)

    img_array = preprocess_input(img_array)

    return img_array

# ===============================
# PREDICTION FUNCTION
# ===============================

def predict_ct_scan(image_path):

    valid, message = validate_file(image_path)

    if not valid:
        return {
            "success": False,
            "error": message
        }

    img = preprocess_ct(image_path)

    preds = model.predict(img)[0]

    pred_class = np.argmax(preds)

    confidence = float(preds[pred_class])

    probabilities = {
        label_map[i]: float(preds[i])
        for i in range(len(preds))
    }

    return {
        "success": True,
        "prediction": label_map[pred_class],
        "confidence": confidence,
        "probabilities": probabilities
    }


# ===============================
# CLI TEST (optional)
# ===============================

if __name__ == "__main__":

    file_path = input("Enter CT image path (.jpg):   ")

    result = predict_ct_scan(file_path)

    print("\nPrediction Result")
    print("-----------------")

    if result["success"]:
        print("Prediction:", result["prediction"])
        print("Confidence:", result["confidence"])
        print("Probabilities:", result["probabilities"])
    else:
        print("Error:", result["error"])
import os
import random
import numpy as np
import librosa
import tensorflow_hub as hub
import joblib

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report


# ==========================================
# LOAD YAMNET MODEL
# ==========================================

print("Loading YAMNet model...")
yamnet_model = hub.load("https://tfhub.dev/google/yamnet/1")


# ==========================================
# DATASET PATH
# ==========================================

dataset_dir = r"C:\Users\joshi\Desktop\Final Pumocare project\Dataset\Audio_data"

print("Dataset path:", dataset_dir)

label_map = {
    "COPD":0,
    "Normal":1,
    "Pneumonia":2
}

chunk_duration = 3
sr = 16000

X = []
y = []

print("\nExtracting features from dataset...")

# ==========================================
# DATA AUGMENTATION FUNCTIONS
# ==========================================

def augment_time_stretch(y):
    rate = random.uniform(0.9, 1.1)
    return librosa.effects.time_stretch(y, rate=rate)


def augment_pitch_shift(y, sr):
    steps = random.randint(-2, 2)
    return librosa.effects.pitch_shift(y, sr=sr, n_steps=steps)


def augment_noise(y):
    noise = np.random.randn(len(y))
    return y + 0.005 * noise


# ==========================================
# FEATURE EXTRACTION
# ==========================================

for label_name, label_idx in label_map.items():

    folder = os.path.join(dataset_dir, label_name)

    print("Reading folder:", folder)

    for file in os.listdir(folder):

        if file.endswith(".wav"):

            path = os.path.join(folder, file)

            waveform, _ = librosa.load(path, sr=sr)
            waveform = waveform.astype(np.float32)

            samples = chunk_duration * sr
            chunks = int(np.ceil(len(waveform) / samples))

            for i in range(chunks):

                start = i * samples
                end = start + samples

                chunk = waveform[start:end]

                if len(chunk) < sr:
                    continue

                scores, emb, _ = yamnet_model(chunk)
                feature = np.mean(emb.numpy(), axis=0)

                X.append(feature)
                y.append(label_idx)

                # augmentations
                for aug in [
                    augment_time_stretch(chunk),
                    augment_pitch_shift(chunk, sr),
                    augment_noise(chunk)
                ]:

                    scores, emb, _ = yamnet_model(aug)
                    feature = np.mean(emb.numpy(), axis=0)

                    X.append(feature)
                    y.append(label_idx)

# ==========================================
# CONVERT TO NUMPY
# ==========================================

X = np.array(X)
y = np.array(y)

print("Total Samples:", X.shape)
print("Feature Size:", X.shape[1])


# ==========================================
# TRAIN MODEL
# ==========================================

print("Training RandomForest model...")

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    stratify=y,
    random_state=42
)

model = RandomForestClassifier(
    n_estimators=100,
    random_state=42,
    n_jobs=-1
)

model.fit(X_train, y_train)

pred = model.predict(X_test)

print("\nClassification Report:\n")
print(classification_report(y_test, pred))


# ==========================================
# SAVE MODEL
# ==========================================

model_path = "breathing_rf_model.joblib"

joblib.dump(model, model_path)

print("\n✅ Audio model saved to:", model_path)
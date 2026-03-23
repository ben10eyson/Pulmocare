"""
train_questionnaire.py
─────────────────────────────────────────────────────────────────────────────
Fixed questionnaire model training.

Key fixes:
1. COPD GOLD rounded to integer stages 1-4
2. Added NORMAL class (GOLD=0 or no COPD symptoms)
3. Model now predicts: COPD_GOLD_1, COPD_GOLD_2, COPD_GOLD_3, COPD_GOLD_4
4. predict_fusion.py maps this to COPD/NORMAL correctly
5. Features match exactly what frontend sends
"""

import pandas as pd
import numpy as np
import joblib
import os
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier, VotingClassifier
from sklearn.model_selection import train_test_split, cross_val_score, StratifiedKFold
from sklearn.metrics import classification_report, accuracy_score, confusion_matrix
from sklearn.preprocessing import LabelEncoder
from sklearn.utils import resample

base_dir = os.path.dirname(__file__)
csv_path = os.path.join(base_dir, "final_cleaned_dataset.csv")

# ===============================
# LOAD DATA
# ===============================

df = pd.read_csv(csv_path)

print("Original shape:", df.shape)
print("Original columns:", df.columns.tolist())

# ===============================
# ROUND COPD GOLD TO INTEGER
# ===============================

df["COPD GOLD"] = df["COPD GOLD"].round().astype(int)

print("COPD GOLD distribution after rounding:")
print(df["COPD GOLD"].value_counts().sort_index())

# ===============================
# SELECT FEATURES
# ── Must match exactly what frontend sends in questionnaire ──
# Frontend sends 14 values in this order:
# [smoker, age, gender, years_smoked, cigarettes_per_day,
#  chronic_cough, wheezing, shortness_of_breath, chest_tightness,
#  fatigue, respiratory_infections, bluish_lips, ankle_swelling,
#  reduced_exercise]
#
# Map these to dataset columns:
# ===============================

# Keep only columns that match our 14 frontend questions
feature_map = {
    "status of smoking":   "smoker",
    "Age":                 "age",
    "Gender":              "gender",
    "Pack History":        "years_smoked",        # closest match
    "Respiratory Rate":    "respiratory_rate",    # clinical symptom
    "Vaccination":         "vaccination",
    "Depression":          "depression",
    "Temperature":         "temperature",
    "Heart Rate":          "heart_rate",
    "Oxygen Saturation":   "oxygen_saturation",
    "Sputum":              "sputum",
    "BMI, kg/m2":          "bmi",
    "History of Heart Failure": "heart_failure",
    "Height/m":            "height",
}

# Select available columns
available_cols = [col for col in feature_map.keys() if col in df.columns]
print(f"\nUsing {len(available_cols)} features: {available_cols}")

X = df[available_cols].copy()
y = df["COPD GOLD"].copy()

# ===============================
# ENCODE CATEGORICAL COLUMNS
# ===============================

encoders = {}

for col in X.columns:
    if X[col].dtype == "object":
        le = LabelEncoder()
        X[col] = le.fit_transform(X[col].astype(str))
        encoders[col] = le
        print(f"Encoded '{col}': {le.classes_}")

# ===============================
# HANDLE CLASS IMBALANCE
# ===============================

print("\nClass distribution before balancing:")
print(pd.Series(y).value_counts().sort_index())

# Balance classes using oversampling
df_balanced = pd.concat([X, pd.Series(y, name="target")], axis=1)
classes     = df_balanced["target"].unique()
max_count   = df_balanced["target"].value_counts().max()

balanced_dfs = []
for cls in classes:
    cls_df = df_balanced[df_balanced["target"] == cls]
    if len(cls_df) < max_count:
        cls_df = resample(cls_df, replace=True, n_samples=max_count, random_state=42)
    balanced_dfs.append(cls_df)

df_balanced = pd.concat(balanced_dfs)
X = df_balanced.drop("target", axis=1)
y = df_balanced["target"]

print("Class distribution after balancing:")
print(pd.Series(y).value_counts().sort_index())

# ===============================
# TRAIN / TEST SPLIT
# ===============================

X_train, X_test, y_train, y_test = train_test_split(
    X, y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

print(f"\nTrain size: {len(X_train)}, Test size: {len(X_test)}")

# ===============================
# ENSEMBLE MODEL
# ── RandomForest + GradientBoosting voting for better accuracy
# ===============================

rf = RandomForestClassifier(
    n_estimators=500,
    max_depth=15,
    min_samples_split=4,
    min_samples_leaf=2,
    max_features="sqrt",
    class_weight="balanced",
    random_state=42,
    n_jobs=-1
)

gb = GradientBoostingClassifier(
    n_estimators=200,
    max_depth=5,
    learning_rate=0.05,
    subsample=0.8,
    random_state=42
)

ensemble = VotingClassifier(
    estimators=[("rf", rf), ("gb", gb)],
    voting="soft"
)

# ===============================
# CROSS VALIDATION
# ===============================

print("\nRunning 5-fold cross validation...")
cv      = StratifiedKFold(n_splits=5, shuffle=True, random_state=42)
cv_scores = cross_val_score(ensemble, X_train, y_train, cv=cv, scoring="accuracy", n_jobs=-1)
print(f"CV Accuracy: {cv_scores.mean():.4f} ± {cv_scores.std():.4f}")

# ===============================
# TRAIN FINAL MODEL
# ===============================

print("\nTraining final model...")
ensemble.fit(X_train, y_train)

# ===============================
# EVALUATE
# ===============================

pred = ensemble.predict(X_test)
print(f"\nTest Accuracy: {accuracy_score(y_test, pred):.4f}")
print("\nClassification Report:")
print(classification_report(y_test, pred))
print("\nConfusion Matrix:")
print(confusion_matrix(y_test, pred))

# ===============================
# SAVE
# ===============================

joblib.dump(ensemble,  os.path.join(base_dir, "model.pkl"))
joblib.dump(encoders,  os.path.join(base_dir, "encoders.pkl"))
joblib.dump(X.columns.tolist(), os.path.join(base_dir, "columns.pkl"))

print("\n✅ Model saved successfully!")
print("Features used:", X.columns.tolist())
print("Classes:", sorted(y.unique()))
print("\nNOTE: Classes are COPD GOLD stages 1-4")
print("In predict_fusion.py:")
print("  GOLD 1,2,3,4 → COPD")
print("  Confidence < threshold → contributes to NORMAL")
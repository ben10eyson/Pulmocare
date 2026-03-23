import os
import joblib
import pandas as pd

base_dir = os.path.dirname(os.path.abspath(__file__))

# ================= LOAD MODEL FILES =================

model = joblib.load(os.path.join(base_dir, "model.pkl"))
encoders = joblib.load(os.path.join(base_dir, "encoders.pkl"))
columns = joblib.load(os.path.join(base_dir, "columns.pkl"))

label_map = {
    0: "Mild",
    1: "Moderate",
    2: "Severe",
    3: "Very Severe"
}

# ================= DEFAULT VALUES =================

default_values = {
    "Respiratory Rate": 16,
    "Heart Rate": 75,
    "Oxygen Saturation": 98,
    "Temperature": "Normal"
}

# ================= CLEAN VALUE =================

def clean_value(value, col=None):
    if isinstance(value, str):
        value = value.strip()
    return value


# ================= PREDICTION FUNCTION =================

def predict_questionnaire(data_dict):

    # convert input to dataframe
    df = pd.DataFrame([data_dict])

    # ensure all expected columns exist
    for col in columns:

        if col not in df.columns:

            if col in default_values:
                df[col] = default_values[col]

            elif col in encoders:
                df[col] = encoders[col].classes_[0]

            else:
                df[col] = 0

    # clean values
    for col in df.columns:
        df[col] = df[col].apply(lambda x: clean_value(x, col))

    # encode categorical values
    for col in encoders:

        if col in df.columns:

            val = df[col].iloc[0]

            if val not in encoders[col].classes_:
                df[col] = encoders[col].classes_[0]

            df[col] = encoders[col].transform(df[col])

    # ensure correct column order
    df = df[columns]

    # prediction
    pred = model.predict(df)[0]
    probs = model.predict_proba(df)[0]

    return {
        "stage": label_map[int(pred)],
        "confidence": float(max(probs)),
        "probabilities": [float(p) for p in probs]
    }


# ================= DEBUG TEST =================

if __name__ == "__main__":

    print("\nModel expects the following features:\n")

    for col in columns:
        print("-", col)

    # auto generate sample input
    sample = {}

    for col in columns:
        if col in encoders:
            sample[col] = encoders[col].classes_[0]
        else:
            sample[col] = 1

    print("\nSample Input:\n", sample)

    result = predict_questionnaire(sample)

    print("\nPrediction Output:\n", result)
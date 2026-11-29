
import sys
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

sys.path.insert(0, str(Path(__file__).resolve().parent))

from terf_inference import TERFInference


DATA_PATH = Path("data/at_terf_v2_sequences.csv")
OUTPUT_PATH = Path("data/at_terf_v2_predictions.csv")

df = pd.read_csv(DATA_PATH)

# Load the original, unchanged TERF model.
terf = TERFInference()


predictions = terf.predict(df)

# Extract prediction fields from the list of dictionaries.
df["TERF_Prediction"] = [
    item["Predicted_Attack"] for item in predictions
]

df["Attack_Probability"] = [
    item["Attack_Probability"] for item in predictions
]

df["Prediction_Confidence"] = [
    item["Confidence"] for item in predictions
]


# Save predictions.
df.to_csv(OUTPUT_PATH, index=False)

y_true = df["Attack_Type"]
y_pred = df["TERF_Prediction"]

print("\n========== TERF V2 EVALUATION ==========")
print("Records:", len(df))
print("Accuracy:", round(accuracy_score(y_true, y_pred), 4))

print("\n========== CLASSIFICATION REPORT ==========")
print(classification_report(
    y_true,
    y_pred,
    labels=["Normal", "Blackhole", "Grayhole", "Flooding", "Scheduling"],
    zero_division=0
))

print("\n========== CONFUSION MATRIX ==========")
labels = ["Normal", "Blackhole", "Grayhole", "Flooding", "Scheduling"]

print(pd.DataFrame(
    confusion_matrix(y_true, y_pred, labels=labels),
    index=labels,
    columns=labels
))

print("\n========== INTERFERENCE ANALYSIS ==========")

normal_interference = df[
    (df["Interference"] == 1) &
    (df["Is_Attack"] == 0)
]

if len(normal_interference):
    false_alarms = (
        normal_interference["TERF_Prediction"] != "Normal"
    ).sum()

    print("Inactive interference records:", len(normal_interference))
    print("False alarms:", false_alarms)
    print(
        "False alarm rate:",
        round(false_alarms / len(normal_interference), 4)
    )

print("\nSaved predictions:", OUTPUT_PATH.resolve())

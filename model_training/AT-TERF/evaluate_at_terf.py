
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    confusion_matrix,
    classification_report
)

df = pd.read_csv("data/at_terf_final_output.csv")

# Actual ground truth
y_true = df["Is_Attack"].astype(int)

# Original TERF: any non-Normal prediction is an alert
y_terf = (df["TERF_Prediction"] != "Normal").astype(int)

# AT-TERF: any non-NORMAL security state is an alert
y_at_terf = (df["Security_State"] != "NORMAL").astype(int)


def evaluate(name, actual, predicted):

    print(f"\n{'=' * 50}")
    print(name)
    print("=" * 50)

    print("Accuracy :", round(accuracy_score(actual, predicted), 4))
    print("Precision:", round(precision_score(actual, predicted, zero_division=0), 4))
    print("Recall   :", round(recall_score(actual, predicted, zero_division=0), 4))
    print("F1 Score :", round(f1_score(actual, predicted, zero_division=0), 4))

    print("\nConfusion Matrix:")
    print(confusion_matrix(actual, predicted))

    print("\nClassification Report:")
    print(classification_report(
        actual,
        predicted,
        target_names=["Normal", "Attack"],
        zero_division=0
    ))


evaluate("ORIGINAL TERF", y_true, y_terf)
evaluate("ADAPTIVE AT-TERF", y_true, y_at_terf)

print("\nSecurity state distribution:")
print(df["Security_State"].value_counts())

print("\nActual attack distribution:")
print(df["Is_Attack"].value_counts())

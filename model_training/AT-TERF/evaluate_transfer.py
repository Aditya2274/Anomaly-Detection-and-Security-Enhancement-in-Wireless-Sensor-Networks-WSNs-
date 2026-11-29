
from pathlib import Path

import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

from terf_inference import TERFInference


def main():

    base_dir = Path(__file__).resolve().parent

    data_path = (
        base_dir / "data"
        / "at_terf_with_temporal_trust.csv"
    )

    df = pd.read_csv(data_path)

    terf = TERFInference()

    # Run inference on the complete dataset.
    predictions = terf.predict(df)

    df["TERF_Prediction"] = [
        result["Predicted_Attack"]
        for result in predictions
    ]

    df["TERF_Attack_Probability"] = [
        result["Attack_Probability"]
        for result in predictions
    ]

    y_true = df["Attack_Type"]
    y_pred = df["TERF_Prediction"]

    labels = [
        "Blackhole",
        "Flooding",
        "Grayhole",
        "Normal",
        "Scheduling"
    ]

    print("\n========== TERF TRANSFER EVALUATION ==========")

    print("\nAccuracy:")
    print(round(accuracy_score(y_true, y_pred), 4))

    print("\nClassification Report:")
    print(
        classification_report(
            y_true,
            y_pred,
            labels=labels,
            zero_division=0
        )
    )

    print("\nConfusion Matrix:")
    print(
        pd.DataFrame(
            confusion_matrix(
                y_true,
                y_pred,
                labels=labels
            ),
            index=labels,
            columns=labels
        )
    )

    print("\nAccuracy by actual attack type:")

    for attack in labels:

        subset = df[df["Attack_Type"] == attack]

        if len(subset) == 0:
            continue

        correct = (
            subset["Attack_Type"]
            == subset["TERF_Prediction"]
        ).sum()

        print(
            f"{attack}: {correct}/{len(subset)} "
            f"({correct / len(subset) * 100:.2f}%)"
        )

    # Save complete predictions for later experiments.
    output_path = (
        base_dir / "data"
        / "terf_transfer_predictions.csv"
    )

    df.to_csv(output_path, index=False)

    print(f"\nPredictions saved to: {output_path}")


if __name__ == "__main__":
    main()

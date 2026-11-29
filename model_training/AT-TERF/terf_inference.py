
from pathlib import Path

import joblib
import numpy as np
import pandas as pd


class TERFInference:

    def __init__(self):

        base_dir = Path(__file__).resolve().parent.parent

        self.model_path = (
            base_dir / "models" / "terf_wsn_model.joblib"
        )

        if not self.model_path.exists():
            raise FileNotFoundError(
                f"Model not found: {self.model_path}"
            )

        bundle = joblib.load(self.model_path)

        self.model = bundle["model"]
        self.scaler = bundle["scaler"]
        self.feature_columns = bundle["feature_columns"]
        self.classes = list(bundle["classes"])

        if not hasattr(self.model, "predict_proba"):
            raise TypeError(
                "The TERF model must support predict_proba()."
            )

        print("TERF model loaded successfully!")
        print("Model:", bundle.get("model_name"))
        print("Version:", bundle.get("version"))
        print("Features:", len(self.feature_columns))
        print("Classes:", self.classes)

    def predict(self, observations):

        if isinstance(observations, dict):
            observations = pd.DataFrame([observations])

        elif not isinstance(observations, pd.DataFrame):
            raise TypeError(
                "Input must be a dictionary or pandas DataFrame."
            )

        missing = [
            col for col in self.feature_columns
            if col not in observations.columns
        ]

        if missing:
            raise ValueError(
                f"Missing model features: {missing}"
            )

        # Preserve the exact training feature order.
        X = observations[self.feature_columns].copy()

        # Reject invalid or non-numeric values.
        X = X.apply(pd.to_numeric, errors="coerce")

        values = X.to_numpy(dtype=float)

        if not np.isfinite(values).all():
            raise ValueError(
                "Input contains NaN or infinite feature values."
            )

        # Apply the original training scaler.
        X_scaled = self.scaler.transform(X)

        # Predict attack class and probabilities.
        predictions = self.model.predict(X_scaled)
        probabilities = self.model.predict_proba(X_scaled)

        results = []

        for i, prediction in enumerate(predictions):

            class_probabilities = {
                str(class_name): float(probability)
                for class_name, probability
                in zip(self.model.classes_, probabilities[i])
            }

            predicted_class = str(prediction)

            results.append({
                "Predicted_Attack": predicted_class,
                "Attack_Probability": float(
                    1 - class_probabilities.get("Normal", 0.0)
                ),
                "Confidence": float(
                    probabilities[i].max()
                ),
                "Class_Probabilities": class_probabilities
            })

        return results


if __name__ == "__main__":

    base_dir = Path(__file__).resolve().parent

    data_path = (
        base_dir / "data"
        / "at_terf_with_temporal_trust.csv"
    )

    if not data_path.exists():
        raise FileNotFoundError(
            "Run temporal_trust.py first."
        )

    df = pd.read_csv(data_path)

    terf = TERFInference()

    # Test a few observations from the dataset.
    sample = df.head(5)

    predictions = terf.predict(sample)

    print("\nTERF prediction results:")

    for i, result in enumerate(predictions):

        print(f"\nObservation {i + 1}")
        print("Actual:", sample.iloc[i]["Attack_Type"])
        print("Predicted:", result["Predicted_Attack"])
        print(
            "Attack probability:",
            round(result["Attack_Probability"], 4)
        )
        print(
            "Confidence:",
            round(result["Confidence"], 4)
        )
        print("Class probabilities:")
        print(result["Class_Probabilities"])

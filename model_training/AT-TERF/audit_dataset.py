
from pathlib import Path
import pandas as pd

base_dir = Path(__file__).resolve().parent

df = pd.read_csv(
    base_dir / "data" / "terf_transfer_predictions.csv"
)

features = [
    "DATA_R",
    "DATA_F",
    "DATA_D",
    "ADV_S",
    "JOIN_S",
    "SCH_S",
    "Energy",
    "Direct_Trust",
    "Control_Trust",
    "Composite_Trust"
]

print("\n========== CLASS-WISE FEATURE AUDIT ==========")

for feature in features:

    print(f"\n--- {feature} ---")

    summary = df.groupby("Attack_Type")[feature].agg(
        ["min", "max", "mean", "std"]
    )

    print(summary.round(4))

print("\n========== PREDICTION CONFIDENCE ==========")

df["Confidence"] = df["TERF_Attack_Probability"]

print(
    df.groupby("Attack_Type")["Confidence"]
    .agg(["min", "max", "mean", "std"])
    .round(4)
)

print("\n========== NODE-LEVEL ATTACK DISTRIBUTION ==========")

print(
    df.groupby(["Node_ID", "Attack_Type"])
    .size()
    .to_string()
)

print("\nDataset audit completed.")

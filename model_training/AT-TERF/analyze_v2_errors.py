
import pandas as pd

df = pd.read_csv("data/at_terf_v2_predictions.csv")

print("\n========== FALSE ALARM ANALYSIS ==========")

normal = df[df["Is_Attack"] == 0].copy()

normal["False_Alarm"] = (
    normal["TERF_Prediction"] != "Normal"
)

print("\nFalse alarm rate by interference:")
print(
    normal.groupby("Interference")["False_Alarm"]
    .agg(["count", "sum", "mean"])
)

print("\n========== FALSE PREDICTION TYPES ==========")

false_alarms = normal[normal["False_Alarm"]]

print(
    false_alarms["TERF_Prediction"]
    .value_counts()
)

print("\n========== ATTACK PROBABILITY ANALYSIS ==========")

print(
    normal.groupby("Interference")["Attack_Probability"]
    .agg(["count", "mean", "median", "max"])
    .round(4)
)

print("\n========== FALSE ALARMS BY NODE ==========")

print(
    false_alarms.groupby("Node_ID")
    .size()
    .sort_values(ascending=False)
    .head(10)
)

print("\n========== ACTIVE ATTACK DETECTION ==========")

active = df[df["Is_Attack"] == 1].copy()

active["Correct"] = (
    active["TERF_Prediction"] == active["Attack_Type"]
)

print(
    active.groupby("Attack_Type")["Correct"]
    .agg(["count", "sum", "mean"])
)

print("\n========== MALICIOUS NODES DURING INACTIVE PERIODS ==========")

inactive_malicious = df[
    (df["Is_Malicious_Node"] == 1) &
    (df["Is_Attack"] == 0)
]

print("Inactive malicious records:", len(inactive_malicious))
print(
    "Predicted as attack:",
    (inactive_malicious["TERF_Prediction"] != "Normal").sum()
)


import pandas as pd

df = pd.read_csv("data/at_terf_v2_predictions.csv")

df = df.sort_values(
    ["Node_ID", "Window"]
).reset_index(drop=True)

# A false alarm occurs when an inactive record is
# classified as an attack.
df["False_Alarm"] = (
    (df["Is_Attack"] == 0) &
    (df["TERF_Prediction"] != "Normal")
).astype(int)

# Identify consecutive false-alarm sequences per node.
df["False_Alarm_Group"] = (
    df.groupby("Node_ID")["False_Alarm"]
    .transform(lambda x: x.ne(x.shift()).cumsum())
)

false_runs = (
    df[df["False_Alarm"] == 1]
    .groupby(["Node_ID", "False_Alarm_Group"])
    .agg(
        Start_Window=("Window", "min"),
        End_Window=("Window", "max"),
        Duration=("Window", "count"),
        Interference_Windows=("Interference", "sum")
    )
    .reset_index()
)

print("\n========== FALSE ALARM RUN ANALYSIS ==========")

print("Total false-alarm runs:", len(false_runs))

if len(false_runs):
    print("\nRun duration statistics:")
    print(false_runs["Duration"].describe())

    print("\nFalse-alarm run distribution:")
    print(
        false_runs["Duration"]
        .value_counts()
        .sort_index()
        .head(20)
    )

    print("\nLongest false-alarm runs:")
    print(
        false_runs.sort_values(
            "Duration", ascending=False
        ).head(15).to_string(index=False)
    )

print("\n========== ATTACK DETECTION RUN ANALYSIS ==========")

df["Correct_Attack"] = (
    (df["Is_Attack"] == 1) &
    (df["TERF_Prediction"] == df["Attack_Type"])
).astype(int)

df["Correct_Group"] = (
    df.groupby("Node_ID")["Correct_Attack"]
    .transform(lambda x: x.ne(x.shift()).cumsum())
)

attack_runs = (
    df[df["Correct_Attack"] == 1]
    .groupby(["Node_ID", "Correct_Group"])
    .agg(
        Duration=("Window", "count"),
        Attack_Type=("Attack_Type", "first")
    )
    .reset_index()
)

print("\nCorrect attack detection runs:")
print("Total runs:", len(attack_runs))

if len(attack_runs):
    print(attack_runs["Duration"].describe())

    print("\nBy attack type:")
    print(
        attack_runs.groupby("Attack_Type")["Duration"]
        .agg(["count", "mean", "max"])
        .round(2)
    )

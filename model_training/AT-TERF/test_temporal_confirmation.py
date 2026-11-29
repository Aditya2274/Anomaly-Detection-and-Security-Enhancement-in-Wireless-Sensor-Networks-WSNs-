
import pandas as pd

df = pd.read_csv("data/at_terf_v2_predictions.csv")

df = df.sort_values(
    ["Node_ID", "Window"]
).reset_index(drop=True)

# TERF considers a record suspicious when its prediction
# is anything other than Normal.
df["Suspicious"] = (
    df["TERF_Prediction"] != "Normal"
).astype(int)

# Test different consecutive-window confirmation lengths.
for k in [1, 2, 3]:

    df[f"Confirmed_{k}"] = (
        df.groupby("Node_ID")["Suspicious"]
        .transform(
            lambda x: (
                x.rolling(k, min_periods=k).sum() == k
            ).astype(int)
        )
    )

    # False alarms: inactive attack windows predicted suspicious.
    inactive = df["Is_Attack"] == 0

    false_alarms = (
        (df.loc[inactive, f"Confirmed_{k}"] == 1).sum()
    )

    inactive_total = inactive.sum()

    # Active attack detection.
    active = df["Is_Attack"] == 1

    detected = (
        (df.loc[active, f"Confirmed_{k}"] == 1).sum()
    )

    active_total = active.sum()

    print(f"\n========== CONFIRMATION: {k} WINDOW(S) ==========")

    print("False alarms:", false_alarms)
    print(
        "False alarm rate:",
        round(false_alarms / inactive_total, 4)
    )

    print("Active attacks detected:", detected)
    print(
        "Active attack detection rate:",
        round(detected / active_total, 4)
    )

    print("\nDetection by attack type:")

    print(
        df.loc[active]
        .groupby("Attack_Type")
        .apply(
            lambda group: pd.Series({
                "Total": len(group),
                "Detected": group[f"Confirmed_{k}"].sum(),
                "Recall": group[f"Confirmed_{k}"].mean()
            }),
            include_groups=False
        ).round(4)
    )

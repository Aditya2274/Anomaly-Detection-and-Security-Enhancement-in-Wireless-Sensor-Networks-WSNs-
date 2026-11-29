
import pandas as pd

df = pd.read_csv("data/at_terf_v2_sequences.csv")

print("\n========== ENERGY DEPLETION BY WINDOW ==========")

for window in [1, 20, 40, 60, 80, 100, 120, 150]:
    subset = df[df["Window"] == window]

    print(
        f"Window {window:3d} | "
        f"Mean Energy: {subset['Energy'].mean():.3f} | "
        f"Minimum: {subset['Energy'].min():.3f} | "
        f"Nodes at minimum: {(subset['Energy'] <= 0.021).sum()}"
    )

print("\n========== ENERGY AT FINAL WINDOW ==========")

final = df[df["Window"] == 150]

print(
    final.groupby("Is_Malicious_Node")["Energy"]
    .agg(["mean", "min", "max"])
    .round(3)
)

print("\n========== ENERGY TRAJECTORY BY NODE ==========")

for node in ["N01_01", "N01_03", "N02_01", "N03_01"]:
    node_df = df[df["Node_ID"] == node].sort_values("Window")

    print(
        node,
        "| Initial:", round(node_df.iloc[0]["Energy"], 3),
        "| Final:", round(node_df.iloc[-1]["Energy"], 3),
        "| At floor:", (node_df["Energy"] <= 0.021).sum()
    )

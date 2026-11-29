
import pandas as pd

from adaptive_trust import AdaptiveTrustEngine

# Load TERF predictions
df = pd.read_csv("data/at_terf_v2_predictions.csv")

# Sort observations chronologically for each node
df = df.sort_values(["Node_ID", "Window"]).reset_index(drop=True)

engine = AdaptiveTrustEngine()

results = []

for _, row in df.iterrows():
    result = engine.update(
        node_id=row["Node_ID"],
        attack_probability=row["Attack_Probability"],
        composite_trust=row["Composite_Trust"]
    )

    results.append(result)

# Attach adaptive trust results
adaptive_df = pd.DataFrame(results)

df["Historical_Trust"] = adaptive_df["Historical_Trust"]
df["Suspicion_Score"] = adaptive_df["Suspicion_Score"]

# Save output
output_path = "data/at_terf_adaptive_predictions.csv"
df.to_csv(output_path, index=False)

print("Adaptive Trust Engine execution completed.")
print("Total observations:", len(df))
print("Unique nodes:", df["Node_ID"].nunique())
print("Output saved:", output_path)


print("\nSample results:")

print(
    df[
        [
            "Node_ID",
            "Window",
            "TERF_Prediction",
            "Attack_Probability",
            "Composite_Trust",
            "Historical_Trust",
            "Suspicion_Score"
        ]
    ].head(10).to_string(index=False)
)

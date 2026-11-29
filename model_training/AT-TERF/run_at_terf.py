
import pandas as pd

from adaptive_trust import AdaptiveTrustEngine
from security_decision import SecurityDecisionEngine

# Load TERF predictions
df = pd.read_csv("data/at_terf_v2_predictions.csv")

# Process each node chronologically
df = df.sort_values(["Node_ID", "Window"]).reset_index(drop=True)

trust_engine = AdaptiveTrustEngine()
decision_engine = SecurityDecisionEngine()

results = []

for _, row in df.iterrows():

    # Stage 1: Adaptive trust
    trust_result = trust_engine.update(
        node_id=row["Node_ID"],
        attack_probability=row["Attack_Probability"],
        composite_trust=row["Composite_Trust"]
    )

    # Stage 2: Security decision
    decision_result = decision_engine.evaluate(
        node_id=row["Node_ID"],
        suspicion_score=trust_result["Suspicion_Score"]
    )

    results.append({
        **trust_result,
        **decision_result
    })

# Merge results
result_df = pd.DataFrame(results)

df["Historical_Trust"] = result_df["Historical_Trust"]
df["Suspicion_Score"] = result_df["Suspicion_Score"]
df["Suspicious_Count"] = result_df["Suspicious_Count"]
df["Security_State"] = result_df["Security_State"]

# Save integrated output
output_path = "data/at_terf_final_output.csv"
df.to_csv(output_path, index=False)

print("AT-TERF pipeline completed!")
print("Total observations:", len(df))
print("Unique nodes:", df["Node_ID"].nunique())

print("\nSecurity state distribution:")
print(df["Security_State"].value_counts())

print("\nSample output:")
print(
    df[
        [
            "Node_ID",
            "Window",
            "TERF_Prediction",
            "Historical_Trust",
            "Suspicion_Score",
            "Security_State"
        ]
    ].head(15).to_string(index=False)
)

print("\nSaved:", output_path)

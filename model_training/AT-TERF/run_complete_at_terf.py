
import pandas as pd

from adaptive_trust import AdaptiveTrustEngine
from security_decision import SecurityDecisionEngine
from neighbor_verification import NeighborVerification
from node_lifecycle import NodeLifecycleManager
from cluster_head_manager import ClusterHeadManager


# --------------------------------------------------
# 1. INITIALIZE ALL AT-TERF COMPONENTS
# --------------------------------------------------

trust_engine = AdaptiveTrustEngine()
decision_engine = SecurityDecisionEngine()
neighbor_verifier = NeighborVerification()
lifecycle_manager = NodeLifecycleManager()

cluster_manager = ClusterHeadManager()


# --------------------------------------------------
# 2. REGISTER FIVE CLUSTERS
# --------------------------------------------------

for i in range(1, 6):

    cluster_id = f"C{i}"
    cluster_head = f"CH{i}"

    members = [
        f"N{i:02d}_{j:02d}"
        for j in range(1, 11)
    ]

    cluster_manager.register_cluster(
        cluster_id,
        cluster_head,
        members
    )


# --------------------------------------------------
# 3. LOAD TERF PREDICTIONS
# --------------------------------------------------

df = pd.read_csv("data/at_terf_v2_predictions.csv")

df = df.sort_values(
    ["Node_ID", "Window"]
).reset_index(drop=True)


# No genuine neighbour reports are available yet.
# Keep this empty until independent reports are supplied.
neighbor_reports = {}


# --------------------------------------------------
# 4. PROCESS NETWORK OBSERVATIONS
# --------------------------------------------------

results = []

for _, row in df.iterrows():

    node_id = row["Node_ID"]

    # Find cluster information
    cluster_id, cluster = cluster_manager.get_cluster(node_id)

    if cluster is None:
        raise ValueError(f"Unregistered node: {node_id}")

    cluster_head = cluster["Cluster_Head"]

    # Adaptive Trust Engine
    trust_result = trust_engine.update(
        node_id=node_id,
        attack_probability=row["Attack_Probability"],
        composite_trust=row["Composite_Trust"]
    )

    # Security Decision Engine
    decision_result = decision_engine.evaluate(
        node_id=node_id,
        suspicion_score=trust_result["Suspicion_Score"]
    )

    security_state = decision_result["Security_State"]

    # Default verification and lifecycle information
    verification_status = "NOT_REQUIRED"
    lifecycle_action = "NO_ACTION"
    lifecycle_state = lifecycle_manager.get_state(node_id)

    # Neighbour verification for isolation candidates
    if security_state == "ISOLATION_CANDIDATE":

        reports = neighbor_reports.get(node_id, [])

        verification_result = neighbor_verifier.verify(
            node_id,
            reports
        )

        verification_status = verification_result["Verification"]

        # Isolation only after verification approval
        lifecycle_result = lifecycle_manager.isolate_node(
            node_id,
            verification_result
        )

        lifecycle_action = lifecycle_result["Action"]
        lifecycle_state = lifecycle_manager.get_state(node_id)

    results.append({
        "Node_ID": node_id,
        "Window": row["Window"],
        "Cluster_ID": cluster_id,
        "Cluster_Head": cluster_head,
        "TERF_Prediction": row["TERF_Prediction"],
        "Attack_Probability": row["Attack_Probability"],
        "Historical_Trust": trust_result["Historical_Trust"],
        "Suspicion_Score": trust_result["Suspicion_Score"],
        "Security_State": security_state,
        "Neighbor_Verification": verification_status,
        "Lifecycle_State": lifecycle_state,
        "Lifecycle_Action": lifecycle_action,
        "Actual_Attack": row["Is_Attack"],
        "Attack_Type": row["Attack_Type"]
    })


# --------------------------------------------------
# 5. SAVE COMPLETE AT-TERF OUTPUT
# --------------------------------------------------

output_df = pd.DataFrame(results)

output_path = "data/at_terf_complete_output.csv"

output_df.to_csv(output_path, index=False)


# --------------------------------------------------
# 6. DISPLAY SYSTEM SUMMARY
# --------------------------------------------------

print("\n========== AT-TERF SYSTEM COMPLETED ==========")

print("Total observations:", len(output_df))
print("Total sensor nodes:", output_df["Node_ID"].nunique())
print("Total clusters:", output_df["Cluster_ID"].nunique())

print("\nCluster Head Mapping:")
print(
    output_df[
        ["Cluster_ID", "Cluster_Head"]
    ].drop_duplicates().to_string(index=False)
)

print("\nSecurity State Distribution:")
print(output_df["Security_State"].value_counts())

print("\nNeighbour Verification:")
print(output_df["Neighbor_Verification"].value_counts())

print("\nLifecycle Actions:")
print(output_df["Lifecycle_Action"].value_counts())

print("\nSample Results:")
print(output_df.head(10).to_string(index=False))

print("\nOutput saved:", output_path)

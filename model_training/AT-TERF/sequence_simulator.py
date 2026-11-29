
from pathlib import Path

import numpy as np
import pandas as pd


# --------------------------------------------------
# AT-TERF: Cluster-Based Sequential WSN Simulator
# --------------------------------------------------

def generate_at_terf_dataset(
    num_clusters=5,
    nodes_per_cluster=10,
    windows=100,
    seed=42
):
    rng = np.random.default_rng(seed)
    rows = []

    for cluster_num in range(1, num_clusters + 1):

        cluster_id = f"C{cluster_num:02d}"
        ch_id = f"CH{cluster_num:02d}"

        for node_num in range(1, nodes_per_cluster + 1):

            node_id = f"N{cluster_num:02d}_{node_num:02d}"

            # Stable membership: each node belongs to one CH
            # CH itself is represented separately.
            attack_type = "Normal"

            # Choose attack behaviour for a subset of nodes.
            attack_start = None

            if node_num == 3:
                attack_type = "Blackhole"
                attack_start = 30

            elif node_num == 5:
                attack_type = "Grayhole"
                attack_start = 40

            elif node_num == 7:
                attack_type = "Flooding"
                attack_start = 50

            elif node_num == 9:
                attack_type = "Scheduling"
                attack_start = 60

            energy = rng.uniform(1.6, 2.0)

            for window in range(1, windows + 1):

                current_attack = (
                    attack_type
                    if attack_start is not None
                    and window >= attack_start
                    else "Normal"
                )

                data_received = int(rng.integers(80, 121))
                data_sent = int(rng.integers(10, 31))

                adv_sent = int(rng.integers(1, 5))
                adv_received = int(rng.integers(3, 9))

                join_sent = int(rng.integers(1, 4))
                join_received = int(rng.integers(2, 7))

                sch_sent = int(rng.integers(1, 5))
                sch_received = int(rng.integers(1, 5))

                # Normal wireless packet loss
                loss_ratio = rng.uniform(0.02, 0.15)

                # Attack-specific behaviour
                if current_attack == "Blackhole":
                    loss_ratio = rng.uniform(0.92, 1.00)

                elif current_attack == "Grayhole":
                    loss_ratio = rng.uniform(0.28, 0.62)

                elif current_attack == "Flooding":
                    adv_sent = int(rng.integers(45, 100))
                    join_sent = int(rng.integers(30, 80))
                    sch_sent = int(rng.integers(20, 50))
                    loss_ratio = rng.uniform(0.18, 0.42)

                elif current_attack == "Scheduling":
                    sch_sent = int(rng.integers(12, 40))
                    sch_received = int(rng.integers(10, 30))
                    loss_ratio = rng.uniform(0.16, 0.38)

                data_dropped = round(
                    data_received * loss_ratio
                )

                data_forwarded = max(
                    0,
                    data_received - data_dropped
                )

                # Energy consumption
                energy_cost = (
                    0.001 * data_sent
                    + 0.0005 * adv_sent
                    + 0.0005 * join_sent
                    + 0.0005 * sch_sent
                )

                energy = max(0.02, energy - energy_cost)

                # Trust calculations
                direct_trust = np.clip(
                    data_forwarded / (data_received + 1e-4),
                    0,
                    1
                )

                energy_trust = np.clip(
                    energy / 2.0,
                    0,
                    1
                )

                total_control = (
                    adv_sent + join_sent + sch_sent
                )

                total_packets = (
                    data_sent
                    + data_received
                    + total_control
                    + 1e-4
                )

                control_trust = np.clip(
                    1 - 1.6 * (total_control / total_packets),
                    0,
                    1
                )

                composite_trust = (
                    0.5 * direct_trust
                    + 0.3 * control_trust
                    + 0.2 * energy_trust
                )

                rows.append({
                    "Window": window,
                    "Cluster_ID": cluster_id,
                    "CH_ID": ch_id,
                    "Node_ID": node_id,

                    "Is_CH": 0,
                    "who_CH": cluster_num,
                    "Dist_To_CH": round(
                        rng.uniform(5, 90), 2
                    ),
                    "Rank": int(rng.integers(1, 6)),

                    "ADV_S": adv_sent,
                    "ADV_R": adv_received,
                    "JOIN_S": join_sent,
                    "JOIN_R": join_received,
                    "SCH_S": sch_sent,
                    "SCH_R": sch_received,

                    "DATA_S": data_sent,
                    "DATA_R": data_received,
                    "DATA_F": data_forwarded,
                    "DATA_D": data_dropped,

                    "Energy": round(energy, 4),

                    "Direct_Trust": round(
                        direct_trust, 4
                    ),
                    "Energy_Trust": round(
                        energy_trust, 4
                    ),
                    "Control_Trust": round(
                        control_trust, 4
                    ),
                    "Composite_Trust": round(
                        composite_trust, 4
                    ),

                    "Attack_Type": current_attack,
                    "Is_Attack": int(
                        current_attack != "Normal"
                    )
                })

    df = pd.DataFrame(rows)

    return df.sort_values(
        ["Cluster_ID", "Node_ID", "Window"]
    ).reset_index(drop=True)


if __name__ == "__main__":

    output_dir = Path(__file__).resolve().parent / "data"
    output_dir.mkdir(parents=True, exist_ok=True)

    df = generate_at_terf_dataset(
        num_clusters=5,
        nodes_per_cluster=10,
        windows=100,
        seed=42
    )

    output_path = output_dir / "at_terf_temporal_sequences.csv"

    df.to_csv(output_path, index=False)

    print("AT-TERF dataset generated successfully!")
    print(f"Total records: {len(df):,}")
    print(f"Total clusters: {df['Cluster_ID'].nunique()}")
    print(f"Total nodes: {df['Node_ID'].nunique()}")
    print(f"Total windows per node: {df['Window'].nunique()}")
    print("\nAttack distribution:")
    print(df["Attack_Type"].value_counts())
    print(f"\nSaved to: {output_path}")

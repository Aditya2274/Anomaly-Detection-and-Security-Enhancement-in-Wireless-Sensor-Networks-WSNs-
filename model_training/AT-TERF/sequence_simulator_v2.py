
from pathlib import Path

import numpy as np
import pandas as pd


ATTACK_TYPES = [
    "Blackhole",
    "Grayhole",
    "Flooding",
    "Scheduling"
]


def generate_at_terf_v2(
    num_clusters=5,
    nodes_per_cluster=10,
    windows=150,
    seed=2026
):
    rng = np.random.default_rng(seed)
    rows = []

    for cluster_num in range(1, num_clusters + 1):

        cluster_id = f"C{cluster_num:02d}"
        ch_id = f"CH{cluster_num:02d}"

        # Randomly select malicious nodes in each cluster.
        candidate_nodes = rng.choice(
            np.arange(1, nodes_per_cluster + 1),
            size=min(4, nodes_per_cluster),
            replace=False
        )

        malicious_nodes = {
            int(node): {
                "attack": rng.choice(ATTACK_TYPES),
                "start": int(rng.integers(20, 90)),
                "on_off": bool(rng.integers(0, 2))
            }
            for node in candidate_nodes
        }

        for node_num in range(1, nodes_per_cluster + 1):

            node_id = f"N{cluster_num:02d}_{node_num:02d}"

            attack_config = malicious_nodes.get(node_num)

            # Each node has its own initial energy.
            energy = float(rng.uniform(1.7, 2.0))

            # Stable physical characteristics per node.
            distance = float(rng.uniform(5, 90))
            rank = int(rng.integers(1, 6))

            for window in range(1, windows + 1):

                actual_attack = (
                    attack_config is not None
                    and window >= attack_config["start"]
                )

                active_attack = actual_attack

                if (
                    actual_attack
                    and attack_config["on_off"]
                ):
                    # Alternate malicious and normal-looking periods.
                    active_attack = (
                        (window - attack_config["start"]) // 8
                    ) % 2 == 0

                attack_type = (
                    attack_config["attack"]
                    if actual_attack
                    else "Normal"
                )

                # Traffic baseline with natural variation.
                data_received = int(rng.integers(85, 116))
                data_sent = int(rng.integers(12, 29))

                adv_sent = int(rng.integers(1, 6))
                adv_received = int(rng.integers(2, 9))

                join_sent = int(rng.integers(1, 5))
                join_received = int(rng.integers(2, 7))

                sch_sent = int(rng.integers(1, 6))
                sch_received = int(rng.integers(1, 6))

                # Normal wireless loss can be temporarily high.
                loss_ratio = float(rng.uniform(0.02, 0.18))

                interference = rng.random() < 0.07

                if interference:
                    loss_ratio = float(rng.uniform(0.20, 0.55))

                # Attack-specific behaviour.
                if active_attack:

                    if attack_type == "Blackhole":
                        loss_ratio = float(
                            rng.uniform(0.65, 0.98)
                        )

                    elif attack_type == "Grayhole":
                        loss_ratio = float(
                            rng.uniform(0.25, 0.75)
                        )

                    elif attack_type == "Flooding":
                        adv_sent += int(rng.integers(5, 35))
                        join_sent += int(rng.integers(3, 25))
                        loss_ratio = float(
                            rng.uniform(0.15, 0.50)
                        )

                    elif attack_type == "Scheduling":
                        sch_sent += int(rng.integers(4, 25))
                        sch_received += int(rng.integers(3, 18))
                        loss_ratio = float(
                            rng.uniform(0.12, 0.45)
                        )

                # Calculate packet observations.
                data_dropped = int(round(
                    data_received * loss_ratio
                ))

                data_forwarded = max(
                    0,
                    data_received - data_dropped
                )

                # Energy consumption: calibrated for a 150-window simulation.
                energy_cost = (
                        0.00008 * data_sent
                        + 0.00003 * adv_sent
                        + 0.00003 * join_sent
                        + 0.00003 * sch_sent
                )

                energy = max(
                    0.02,
                    energy - energy_cost
                )

                # Trust calculations.
                direct_trust = np.clip(
                    data_forwarded / (data_received + 1e-6),
                    0,
                    1
                )

                energy_trust = np.clip(
                    energy / 2.0,
                    0,
                    1
                )

                control_total = (
                    adv_sent + join_sent + sch_sent
                )

                total_packets = (
                    data_sent
                    + data_received
                    + control_total
                    + 1e-6
                )

                control_trust = np.clip(
                    1 - 1.6 * (
                        control_total / total_packets
                    ),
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
                    "Dist_To_CH": round(distance, 2),
                    "Rank": rank,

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

                    # Ground truth: malicious node identity.
                    "Is_Malicious_Node": int(
                        attack_config is not None
                    ),

                    # Ground truth: whether attack is active now.
                    "Is_Attack": int(active_attack),

                    "Attack_Type": (
                        attack_type
                        if active_attack
                        else "Normal"
                    ),

                    "Interference": int(interference),

                    "Attack_Start_Window": (
                        attack_config["start"]
                        if attack_config is not None
                        else -1
                    ),

                    "On_Off_Attack": int(
                        attack_config["on_off"]
                        if attack_config is not None
                        else False
                    )
                })

    df = pd.DataFrame(rows)

    return df.sort_values(
        ["Cluster_ID", "Node_ID", "Window"]
    ).reset_index(drop=True)


if __name__ == "__main__":

    base_dir = Path(__file__).resolve().parent
    output_dir = base_dir / "data"
    output_dir.mkdir(parents=True, exist_ok=True)

    df = generate_at_terf_v2(
        num_clusters=5,
        nodes_per_cluster=10,
        windows=150,
        seed=2026
    )

    output_path = (
        output_dir / "at_terf_v2_sequences.csv"
    )

    df.to_csv(output_path, index=False)

    print("\nAT-TERF V2 dataset generated")
    print("=" * 45)

    print("Records:", len(df))
    print("Clusters:", df["Cluster_ID"].nunique())
    print("Nodes:", df["Node_ID"].nunique())
    print("Windows:", df["Window"].nunique())

    print("\nAttack records:")
    print(df["Attack_Type"].value_counts())

    print("\nMalicious nodes:")
    print(
        df.groupby("Node_ID")["Is_Malicious_Node"]
        .max()
        .sum()
    )

    print("\nInterference records:")
    print(df["Interference"].sum())

    print("\nSaved:", output_path)

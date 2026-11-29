
import pandas as pd


class TemporalTrustEngine:

    def __init__(self, alpha=0.7):
        if not 0 <= alpha < 1:
            raise ValueError("alpha must be between 0 and 1")

        self.alpha = alpha
        self.node_history = {}

    def update(self, node_id, current_trust):

        current_trust = float(current_trust)

        if not 0.0 <= current_trust <= 1.0:
            raise ValueError("Trust must be between 0 and 1")

        previous_trust = self.node_history.get(node_id)

        if previous_trust is None:
            historical_trust = current_trust
        else:
            historical_trust = (
                self.alpha * previous_trust
                + (1 - self.alpha) * current_trust
            )

        trust_change = (
            historical_trust - previous_trust
            if previous_trust is not None
            else 0.0
        )

        self.node_history[node_id] = historical_trust

        return {
            "Historical_Trust": historical_trust,
            "Trust_Change": trust_change
        }

    def reset(self):
        self.node_history.clear()


def calculate_temporal_trust(
    dataframe,
    alpha=0.7
):

    required_columns = [
        "Node_ID",
        "Window",
        "Composite_Trust"
    ]

    missing = [
        col for col in required_columns
        if col not in dataframe.columns
    ]

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    df = dataframe.copy()

    df = df.sort_values(
        ["Cluster_ID", "Node_ID", "Window"]
    ).reset_index(drop=True)

    engine = TemporalTrustEngine(alpha=alpha)

    historical_values = []
    change_values = []

    for _, row in df.iterrows():

        result = engine.update(
            row["Node_ID"],
            row["Composite_Trust"]
        )

        historical_values.append(
            result["Historical_Trust"]
        )

        change_values.append(
            result["Trust_Change"]
        )

    df["Historical_Trust"] = historical_values
    df["Trust_Change"] = change_values

    return df


if __name__ == "__main__":

    from pathlib import Path

    base_dir = Path(__file__).resolve().parent

    input_path = (
        base_dir / "data"
        / "at_terf_temporal_sequences.csv"
    )

    output_path = (
        base_dir / "data"
        / "at_terf_with_temporal_trust.csv"
    )

    df = pd.read_csv(input_path)

    result = calculate_temporal_trust(
        df,
        alpha=0.7
    )

    result.to_csv(output_path, index=False)

    print("Temporal trust calculated successfully!")

    print("\nSample records:")
    print(
        result[
            [
                "Node_ID",
                "Window",
                "Composite_Trust",
                "Historical_Trust",
                "Trust_Change"
            ]
        ].head(10).to_string(index=False)
    )

    print(f"\nSaved to: {output_path}")

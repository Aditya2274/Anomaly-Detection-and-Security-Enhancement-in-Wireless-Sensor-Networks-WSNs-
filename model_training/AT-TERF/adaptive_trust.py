
class AdaptiveTrustEngine:
    """
    Maintains historical trust and adaptive suspicion
    for each WSN sensor node.
    """

    def __init__(self, alpha=0.7, attack_weight=0.6, trust_weight=0.4,
                 deviation_monitor=None):
        self.alpha = alpha
        self.attack_weight = attack_weight
        self.trust_weight = trust_weight

        # Optional TrustDeviationMonitor (trust_deviation.py). When set and
        # update() receives direct_trust, suspicion becomes
        # max(classifier-based suspicion, calibrated trust deviation).
        self.deviation_monitor = deviation_monitor

        # Independent historical trust for each node
        self.node_trust = {}

    def update(self, node_id, attack_probability, composite_trust, direct_trust=None):
        """
        Update a node's trust and calculate suspicion.

        attack_probability: TERF probability of an attack (0 to 1)
        composite_trust: Current trust score (0 to 1)
        direct_trust: optional forwarding trust DATA_F / DATA_R (0 to 1),
                      used only when a deviation monitor is configured
        """

        attack_probability = float(attack_probability)
        composite_trust = float(composite_trust)

        if not 0 <= attack_probability <= 1:
            raise ValueError("Attack probability must be between 0 and 1.")

        if not 0 <= composite_trust <= 1:
            raise ValueError("Composite trust must be between 0 and 1.")

        # First observation initializes historical trust
        if node_id not in self.node_trust:
            historical_trust = composite_trust
        else:
            previous_trust = self.node_trust[node_id]

            # Exponential Weighted Moving Average
            historical_trust = (
                self.alpha * previous_trust
                + (1 - self.alpha) * composite_trust
            )

        self.node_trust[node_id] = historical_trust

        # Adaptive suspicion score
        suspicion = (
            self.attack_weight * attack_probability
            + self.trust_weight * (1 - historical_trust)
        )

        result = {
            "Node_ID": node_id,
            "Attack_Probability": round(attack_probability, 4),
            "Current_Trust": round(composite_trust, 4),
            "Historical_Trust": round(historical_trust, 4),
            "Suspicion_Score": round(suspicion, 4)
        }

        if self.deviation_monitor is not None and direct_trust is not None:
            deviation = self.deviation_monitor.update(node_id, direct_trust)
            result["Classifier_Suspicion"] = round(suspicion, 4)
            result["Trust_Z"] = deviation["Trust_Z"]
            result["Deviation_Score"] = deviation["Deviation_Score"]
            result["Suspicion_Score"] = round(max(suspicion, deviation["Deviation_Score"]), 4)

        return result

    def get_trust(self, node_id):
        """Get the current historical trust of a node."""
        return self.node_trust.get(node_id)

    def reset_node(self, node_id):
        """Reset a node's trust history."""
        self.node_trust.pop(node_id, None)
        if self.deviation_monitor is not None:
            self.deviation_monitor.reset_node(node_id)

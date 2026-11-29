
class SecurityDecisionEngine:

    def __init__(
        self,
        suspicious_threshold=0.50,
        verification_threshold=0.65,
        confirmation_windows=3
    ):
        self.suspicious_threshold = suspicious_threshold
        self.verification_threshold = verification_threshold
        self.confirmation_windows = confirmation_windows

        self.node_states = {}
        self.suspicious_counts = {}

    def evaluate(self, node_id, suspicion_score):

        state = self.node_states.get(node_id, "NORMAL")
        count = self.suspicious_counts.get(node_id, 0)

        if suspicion_score >= self.suspicious_threshold:
            count += 1
        else:
            count = 0

        if count >= self.confirmation_windows:
            state = "ISOLATION_CANDIDATE"

        elif count >= 2 or suspicion_score >= self.verification_threshold:
            state = "VERIFICATION"

        elif count == 1:
            state = "SUSPICIOUS"

        else:
            state = "NORMAL"

        self.suspicious_counts[node_id] = count
        self.node_states[node_id] = state

        return {
            "Node_ID": node_id,
            "Suspicion_Score": round(suspicion_score, 4),
            "Suspicious_Count": count,
            "Security_State": state
        }

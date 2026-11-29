
class NodeLifecycleManager:

    def __init__(self, recovery_windows=5):
        self.recovery_windows = recovery_windows
        self.node_states = {}
        self.recovery_counts = {}

    def isolate_node(self, node_id, verification_result):

        if not verification_result.get("Isolation_Approved", False):
            return {
                "Node_ID": node_id,
                "State": self.node_states.get(node_id, "NORMAL"),
                "Action": "ISOLATION_REJECTED"
            }

        self.node_states[node_id] = "ISOLATED"
        self.recovery_counts[node_id] = 0

        return {
            "Node_ID": node_id,
            "State": "ISOLATED",
            "Action": "NODE_ISOLATED"
        }

    def begin_recovery(self, node_id):

        if self.node_states.get(node_id) != "ISOLATED":
            return {
                "Node_ID": node_id,
                "Action": "RECOVERY_NOT_ALLOWED"
            }

        self.node_states[node_id] = "RECOVERY_VERIFICATION"
        self.recovery_counts[node_id] = 0

        return {
            "Node_ID": node_id,
            "State": "RECOVERY_VERIFICATION",
            "Action": "RECOVERY_STARTED"
        }

    def evaluate_recovery(self, node_id, normal_observation):

        if self.node_states.get(node_id) != "RECOVERY_VERIFICATION":
            return {
                "Node_ID": node_id,
                "Action": "RECOVERY_NOT_ACTIVE"
            }

        if normal_observation:
            self.recovery_counts[node_id] += 1
        else:
            self.recovery_counts[node_id] = 0

        if self.recovery_counts[node_id] >= self.recovery_windows:
            self.node_states[node_id] = "NORMAL"
            self.recovery_counts[node_id] = 0

            return {
                "Node_ID": node_id,
                "State": "NORMAL",
                "Action": "NODE_RESTORED"
            }

        return {
            "Node_ID": node_id,
            "State": "RECOVERY_VERIFICATION",
            "Recovery_Count": self.recovery_counts[node_id],
            "Action": "RECOVERY_PENDING"
        }

    def get_state(self, node_id):
        return self.node_states.get(node_id, "NORMAL")

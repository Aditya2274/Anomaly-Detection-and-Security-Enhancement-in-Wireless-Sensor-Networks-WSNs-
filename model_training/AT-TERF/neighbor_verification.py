
class NeighborVerification:

    def __init__(self, minimum_reports=3, agreement_threshold=0.67):
        self.minimum_reports = minimum_reports
        self.agreement_threshold = agreement_threshold

    def verify(self, node_id, neighbor_reports):
        """
        neighbor_reports: list of independent boolean reports.
        True = neighbour observed suspicious behaviour.
        False = neighbour did not observe suspicious behaviour.
        """

        total_reports = len(neighbor_reports)

        if total_reports < self.minimum_reports:
            return {
                "Node_ID": node_id,
                "Verification": "INSUFFICIENT_EVIDENCE",
                "Reports": total_reports,
                "Agreement": 0.0,
                "Isolation_Approved": False
            }

        suspicious_reports = sum(neighbor_reports)
        agreement = suspicious_reports / total_reports

        approved = agreement >= self.agreement_threshold

        return {
            "Node_ID": node_id,
            "Verification": (
                "VERIFIED_MALICIOUS" if approved
                else "NOT_VERIFIED"
            ),
            "Reports": total_reports,
            "Agreement": round(agreement, 4),
            "Isolation_Approved": approved
        }

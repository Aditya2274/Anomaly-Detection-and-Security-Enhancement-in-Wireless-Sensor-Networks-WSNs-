
class ClusterHeadManager:

    def __init__(self):
        self.clusters = {}

    def register_cluster(self, cluster_id, cluster_head_id, member_nodes):
        self.clusters[cluster_id] = {
            "Cluster_Head": cluster_head_id,
            "Members": member_nodes
        }

    def get_cluster(self, node_id):
        for cluster_id, cluster in self.clusters.items():
            if node_id in cluster["Members"]:
                return cluster_id, cluster

        return None, None

    def get_cluster_head(self, node_id):
        cluster_id, cluster = self.get_cluster(node_id)

        if cluster is None:
            return None

        return cluster["Cluster_Head"]

    def get_members(self, cluster_id):
        return self.clusters.get(cluster_id, {}).get("Members", [])

    def get_cluster_summary(self):
        summary = []

        for cluster_id, cluster in self.clusters.items():
            summary.append({
                "Cluster_ID": cluster_id,
                "Cluster_Head": cluster["Cluster_Head"],
                "Member_Count": len(cluster["Members"]),
                "Members": cluster["Members"]
            })

        return summary

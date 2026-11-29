
from cluster_head_manager import ClusterHeadManager

manager = ClusterHeadManager()

# Register five clusters with ten sensor nodes each
for i in range(1, 6):

    cluster_id = f"C{i}"
    cluster_head = f"CH{i}"

    members = [
        f"N{i:02d}_{j:02d}"
        for j in range(1, 11)
    ]

    manager.register_cluster(
        cluster_id,
        cluster_head,
        members
    )

print("CLUSTER NETWORK SUMMARY")

for cluster in manager.get_cluster_summary():
    print(cluster)

print("\nNode N03_05 belongs to:")
print(manager.get_cluster("N03_05")[0])

print("\nIts Cluster Head:")
print(manager.get_cluster_head("N03_05"))

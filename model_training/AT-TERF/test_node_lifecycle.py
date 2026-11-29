
from node_lifecycle import NodeLifecycleManager

manager = NodeLifecycleManager(recovery_windows=5)

node_id = "N01_01"

# Simulate successful neighbour verification
verification = {
    "Isolation_Approved": True
}

print("\n1. Isolation:")
print(manager.isolate_node(node_id, verification))

print("\n2. Begin recovery:")
print(manager.begin_recovery(node_id))

print("\n3. Recovery observations:")

for i in range(5):
    result = manager.evaluate_recovery(node_id, True)
    print(result)

print("\n4. Final node state:")
print(manager.get_state(node_id))

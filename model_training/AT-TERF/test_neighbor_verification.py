
from neighbor_verification import NeighborVerification

verifier = NeighborVerification()

tests = [
    ("N01_01", [True, True, True, True]),
    ("N01_02", [True, False, False, True]),
    ("N01_03", [True, True])
]

for node_id, reports in tests:
    print(verifier.verify(node_id, reports))

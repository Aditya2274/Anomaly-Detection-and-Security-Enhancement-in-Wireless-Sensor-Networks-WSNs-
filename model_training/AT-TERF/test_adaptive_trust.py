
from adaptive_trust import AdaptiveTrustEngine

engine = AdaptiveTrustEngine()

node = "N01_01"

observations = [
    (0.05, 0.95),
    (0.10, 0.90),
    (0.85, 0.45),
    (0.95, 0.30),
    (0.90, 0.25),
]

for attack_probability, composite_trust in observations:
    result = engine.update(
        node_id=node,
        attack_probability=attack_probability,
        composite_trust=composite_trust
    )

    print(result)

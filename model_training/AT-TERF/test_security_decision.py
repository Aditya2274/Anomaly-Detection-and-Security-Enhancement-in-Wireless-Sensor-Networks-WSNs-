
from security_decision import SecurityDecisionEngine

engine = SecurityDecisionEngine()

node_id = "N01_01"

scores = [0.10, 0.55, 0.70, 0.75, 0.80, 0.20]

for score in scores:
    result = engine.evaluate(node_id, score)
    print(result)

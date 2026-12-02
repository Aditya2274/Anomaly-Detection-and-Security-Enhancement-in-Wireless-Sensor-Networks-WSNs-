"""Checks for TrustDeviationMonitor and its integration into AdaptiveTrustEngine.

Run: python test_trust_deviation.py   (exits non-zero on failure)
"""
import random

from adaptive_trust import AdaptiveTrustEngine
from trust_deviation import TrustDeviationMonitor, calibrate_z_threshold

random.seed(0)

# 1. Without a monitor the engine output is unchanged (backward compatible)
plain, with_mon = AdaptiveTrustEngine(), AdaptiveTrustEngine(deviation_monitor=TrustDeviationMonitor(0.93, 0.05))
a = plain.update("n", 0.1, 0.9)
b = with_mon.update("n", 0.1, 0.9)            # no direct_trust given -> monitor unused
assert a == b, (a, b)

# 2. Early windows (< min_windows) never raise suspicion
m = TrustDeviationMonitor(0.93, 0.05, z_threshold=2.0, min_windows=3)
assert m.update("x", 0.0)["Deviation_Score"] == 0.0
assert m.update("x", 0.0)["Deviation_Score"] == 0.0
assert m.update("x", 0.0)["Deviation_Score"] == 1.0   # third window: strongly below baseline

# 3. A node at exactly the baseline gets zero deviation
m = TrustDeviationMonitor(0.93, 0.05)
for _ in range(10):
    r = m.update("ok", 0.93)
assert r["Deviation_Score"] == 0.0 and abs(r["Trust_Z"]) < 1e-9

# 4. z == threshold maps to 0.5, the SecurityDecisionEngine's suspicious threshold
m = TrustDeviationMonitor(0.90, 0.10, z_threshold=2.0, window=4, min_windows=1)
for _ in range(4):
    r = m.update("t", 0.80)          # mean 0.80, se = 0.10/2 = 0.05 -> z = 2.0
assert abs(r["Trust_Z"] - 2.0) < 1e-6 and abs(r["Deviation_Score"] - 0.5) < 1e-6

# 5. Suspicion is the max of classifier suspicion and deviation
eng = AdaptiveTrustEngine(deviation_monitor=TrustDeviationMonitor(0.93, 0.05, min_windows=1))
r = eng.update("low_rate", attack_probability=0.0, composite_trust=0.8, direct_trust=0.80)
assert r["Suspicion_Score"] == max(r["Classifier_Suspicion"], r["Deviation_Score"])
assert r["Deviation_Score"] > r["Classifier_Suspicion"]

# 6. Invalid input is rejected
for bad in (-0.1, 1.5):
    try:
        TrustDeviationMonitor(0.9, 0.05).update("b", bad)
        raise AssertionError("accepted invalid trust")
    except ValueError:
        pass

# 7. Calibration keeps the node-level false-alarm rate at or below the target
normal = [[min(1.0, max(0.0, random.gauss(0.93, 0.05))) for _ in range(30)] for _ in range(300)]
z, fpr = calibrate_z_threshold(normal, 0.93, 0.05, target_fpr=0.02)
assert fpr <= 0.02 and z > 0, (z, fpr)

# 8. reset_node clears the monitor history too
eng.reset_node("low_rate")
assert "low_rate" not in eng.deviation_monitor.history

print("All trust-deviation checks passed (calibrated z = %.3f, FPR = %.3f)" % (z, fpr))

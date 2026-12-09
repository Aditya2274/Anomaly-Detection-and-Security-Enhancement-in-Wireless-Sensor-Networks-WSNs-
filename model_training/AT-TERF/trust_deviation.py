"""Calibrated trust-deviation monitor for AT-TERF.

Why: per-window classifiers (TERF) cannot see Grayhole nodes that drop only
10-25% of packets: a single window looks like ordinary wireless loss
(pipeline/04). Averaged over several windows, however, such a node's forwarding
trust sits clearly below that of normal nodes (pipeline/06).

How: for every node keep the Direct_Trust values of its last `window` windows.
Compare their mean with the baseline of normal nodes using a one-sided z-test:

    z = (mu_normal - mean_recent) / (sigma_normal / sqrt(n))

and map it to a deviation score in [0, 1] so that z == z_threshold gives 0.5,
the SecurityDecisionEngine's "suspicious" threshold:

    deviation = clip(z / (2 * z_threshold), 0, 1)

AdaptiveTrustEngine uses max(classifier-based suspicion, deviation), so every
existing detection is kept and slow, low-rate droppers are added. The baseline
(mu_normal, sigma_normal) and z_threshold are fitted on NORMAL nodes only, so
the false-alarm rate is set by calibration rather than by attack data.
"""

from collections import deque
import math


class TrustDeviationMonitor:

    def __init__(self, baseline_mean, baseline_std, z_threshold=2.326,
                 window=20, min_windows=3):
        if baseline_std <= 0:
            raise ValueError("baseline_std must be positive")
        if not 0 < baseline_mean <= 1:
            raise ValueError("baseline_mean must be in (0, 1]")
        if z_threshold <= 0 or window < 1 or min_windows < 1:
            raise ValueError("z_threshold, window and min_windows must be positive")
        self.baseline_mean = float(baseline_mean)
        self.baseline_std = float(baseline_std)
        self.z_threshold = float(z_threshold)
        self.window = int(window)
        self.min_windows = int(min_windows)
        self.history = {}

    @classmethod
    def from_normal_trust(cls, normal_direct_trust, **kwargs):
        """Fit the baseline from per-window Direct_Trust values of normal nodes."""
        values = [float(v) for v in normal_direct_trust]
        if len(values) < 2:
            raise ValueError("need at least two normal observations")
        mean = sum(values) / len(values)
        var = sum((v - mean) ** 2 for v in values) / (len(values) - 1)
        return cls(mean, math.sqrt(var), **kwargs)

    def update(self, node_id, direct_trust):
        direct_trust = float(direct_trust)
        if not 0.0 <= direct_trust <= 1.0:
            raise ValueError("Direct trust must be between 0 and 1")
        hist = self.history.setdefault(node_id, deque(maxlen=self.window))
        hist.append(direct_trust)
        n = len(hist)
        mean = sum(hist) / n
        z = (self.baseline_mean - mean) / (self.baseline_std / math.sqrt(n))
        score = 0.0 if n < self.min_windows else min(1.0, max(0.0, z / (2 * self.z_threshold)))
        return {
            "Recent_Mean_Trust": round(mean, 4),
            "Windows": n,
            "Trust_Z": round(z, 4),
            "Deviation_Score": round(score, 4),
        }

    def reset_node(self, node_id):
        self.history.pop(node_id, None)


def calibrate_z_threshold(normal_sequences, baseline_mean, baseline_std, target_fpr=0.01,
                          window=20, min_windows=3, decision_kwargs=None):
    """Smallest z threshold whose node-level false-alarm rate on normal nodes <= target.

    normal_sequences: list of per-node lists of Direct_Trust values (one value per window).
    A false alarm = the node reaches ISOLATION_CANDIDATE at any window when driven by the
    deviation score alone (the classifier part is added on top at run time).
    """
    from security_decision import SecurityDecisionEngine

    def node_fpr(z_thr):
        flagged = 0
        for seq in normal_sequences:
            mon = TrustDeviationMonitor(baseline_mean, baseline_std, z_thr, window, min_windows)
            dec = SecurityDecisionEngine(**(decision_kwargs or {}))
            for value in seq:
                s = mon.update("n", value)["Deviation_Score"]
                if dec.evaluate("n", s)["Security_State"] == "ISOLATION_CANDIDATE":
                    flagged += 1
                    break
        return flagged / len(normal_sequences)

    lo, hi = 0.5, 10.0
    if node_fpr(hi) > target_fpr:
        raise ValueError("target false-alarm rate not reachable")
    for _ in range(30):                     # binary search on the threshold
        mid = (lo + hi) / 2
        if node_fpr(mid) <= target_fpr:
            hi = mid
        else:
            lo = mid
    return hi, node_fpr(hi)

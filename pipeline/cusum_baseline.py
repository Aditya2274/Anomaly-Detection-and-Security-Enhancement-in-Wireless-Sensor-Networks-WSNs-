"""One-sided CUSUM on forwarding trust: the classical sequential change detector
(Page, 1954), used as a baseline for the AT-TERF trust-deviation monitor.

For each node:   S_t = max(0, S_{t-1} + (mu0 - x_t) - k),   alarm when S_t >= h
where x_t is the window's Direct_Trust, mu0 the honest baseline mean, k the
allowance (default 0.5 * sigma0, i.e. tuned to detect a downward shift of about
one honest standard deviation) and h the decision threshold. h is calibrated on
honest nodes only so that at most `target_fpr` of them ever alarm within the
horizon, exactly like the deviation monitor's z threshold.
"""

import numpy as np


def cusum_paths(trust_matrix, mu0, k):
    """CUSUM statistic for every node (rows) and window (columns)."""
    x = np.asarray(trust_matrix, dtype=float)
    s = np.zeros_like(x)
    prev = np.zeros(x.shape[0])
    for t in range(x.shape[1]):
        prev = np.maximum(0.0, prev + (mu0 - x[:, t]) - k)
        s[:, t] = prev
    return s


def calibrate_h(honest_trust_matrix, mu0, k, target_fpr=0.01):
    """Smallest h such that the share of honest nodes that ever alarm is <= target_fpr."""
    peak = cusum_paths(honest_trust_matrix, mu0, k).max(axis=1)
    # alarm iff peak >= h  ->  choose h just above the (1 - target) quantile of the peaks
    h = float(np.quantile(peak, 1.0 - target_fpr, method="higher")) + 1e-9
    return h, float((peak >= h).mean())


def first_alarm(trust_matrix, mu0, k, h):
    """Window index (1-based) of the first alarm per node; np.inf if never."""
    s = cusum_paths(trust_matrix, mu0, k)
    hit = s >= h
    idx = np.where(hit.any(axis=1), hit.argmax(axis=1) + 1, np.inf)
    return idx, s

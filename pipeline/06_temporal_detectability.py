"""Temporal detectability of low-rate Grayhole nodes.

Question: per-window classifiers cannot see Grayhole nodes dropping less than
~25% of packets (pipeline/04). Can evidence accumulated over time windows
catch them, at a controlled false-alarm rate?

Setup (synthetic, same distributions as pipeline/01):
  - Normal nodes: every window draws loss ~ Beta(1.5, 20) (mean ~7%).
  - Grayhole nodes: every window drops each transit packet independently with
    probability d (binomial), i.e. a constant-rate selective-forwarding attacker.
  - Each node is observed for 30 windows.

Detectors, evaluated per NODE after k windows:
  TERF (window k)        : results/terf_model.joblib flags window k as an attack
  TERF (any of k)        : any of the first k windows flagged
  AT-TERF                : the implemented engines (model_training/AT-TERF:
                           AdaptiveTrustEngine + SecurityDecisionEngine) fed with
                           TERF attack probability and composite trust; flag =
                           node reached ISOLATION_CANDIDATE by window k
  Mean trust (k)         : mean Direct_Trust over the first k windows, threshold
                           calibrated on separate Normal nodes for a 1% node FPR
  EWMA trust (k)         : AT-TERF's EWMA (alpha = 0.7) of Direct_Trust, same
                           1% calibration
  CUSUM (trust)          : one-sided CUSUM on Direct_Trust (Page 1954), allowance
                           k = 0.5 * sigma0, threshold h calibrated on the same honest
                           nodes for a 1% node-level false-alarm rate over 30 windows
  AT-TERF + deviation    : the same engines with the calibrated TrustDeviationMonitor
                           (trust_deviation.py): suspicion = max(classifier-based,
                           trust deviation); z threshold calibrated on the separate
                           Normal nodes for a 1% node-level false-alarm rate over 30 windows

Writes NEW files only:
  results/temporal_detectability.csv, results/temporal_detectability_report.txt
"""

import os
import sys
import time
import warnings

import joblib
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, '..', 'model_training', 'AT-TERF'))
from adaptive_trust import AdaptiveTrustEngine          # noqa: E402
from security_decision import SecurityDecisionEngine    # noqa: E402
from trust_deviation import TrustDeviationMonitor, calibrate_z_threshold  # noqa: E402
sys.path.insert(0, HERE)
from cusum_baseline import calibrate_h, first_alarm                       # noqa: E402

EPS = 1e-4
WINDOWS = 30
K_REPORT = [1, 3, 5, 10, 20, 30]
DROP_LEVELS = [0.08, 0.10, 0.11, 0.12, 0.13, 0.15, 0.18, 0.20, 0.25, 0.30]
N_NORMAL_EVAL, N_NORMAL_CAL, N_GRAY = 2000, 2000, 500
TARGET_FPR = 0.01
CLUSTER_CH = {1: 10, 2: 30, 3: 50, 4: 70, 5: 90}


def node_windows(n_nodes, kind, drop, rng, loss_ab=(1.5, 20.0)):
    """n_nodes x WINDOWS rows following pipeline/01 (Normal or Grayhole branch).

    loss_ab: Beta(a, b) parameters of honest per-window loss (default as in pipeline/01;
    pipeline/09 varies them for the noise sensitivity analysis)."""
    n = n_nodes * WINDOWS
    node = np.repeat(np.arange(n_nodes), WINDOWS)
    window = np.tile(np.arange(1, WINDOWS + 1), n_nodes)
    node_id = np.repeat(rng.integers(1, 101, size=n_nodes), WINDOWS)  # fixed per node
    dist = np.repeat(rng.uniform(5.0, 90.0, size=n_nodes), WINDOWS)
    rank = np.repeat(rng.integers(1, 6, size=n_nodes), WINDOWS)
    data_s = rng.integers(10, 80, size=n)
    data_r = rng.integers(30, 220, size=n)
    adv_s, adv_r = rng.integers(1, 6, size=n), rng.integers(4, 28, size=n)
    join_s, join_r = rng.integers(1, 5, size=n), rng.integers(2, 12, size=n)
    sch_s, sch_r = rng.integers(1, 6, size=n), rng.integers(1, 6, size=n)
    energy_base = rng.uniform(0.7, 2.0, size=n)
    if kind == 'Normal':
        ratio = rng.beta(loss_ab[0], loss_ab[1], size=n)
        energy = np.clip(energy_base - rng.uniform(0.04, 0.18, size=n), 0.1, 2.0)
    else:
        ratio = None
        energy = np.clip(energy_base - rng.uniform(0.05, 0.20, size=n), 0.1, 2.0)
    if kind == 'Normal':
        data_d = np.round(data_r * ratio).astype(int)       # as in pipeline/01
    else:
        data_d = rng.binomial(data_r, drop)                  # each packet dropped with probability d
    data_f = np.maximum(0, data_r - data_d)
    df = pd.DataFrame({
        'node': node, 'Window': window, 'Dist_To_CH': np.round(dist, 2), 'Rank': rank,
        'ADV_S': adv_s, 'ADV_R': adv_r, 'JOIN_S': join_s, 'JOIN_R': join_r, 'SCH_S': sch_s, 'SCH_R': sch_r,
        'DATA_S': data_s, 'DATA_R': data_r, 'DATA_F': data_f, 'DATA_D': data_d, 'Energy': np.round(energy, 4),
    })
    cluster = (node_id - 1) // 20 + 1
    df['who_CH'] = pd.Series(cluster).map(CLUSTER_CH).to_numpy()
    df['Is_CH'] = (node_id == df['who_CH']).astype(int)
    direct = np.clip(df['DATA_F'] / (df['DATA_R'] + EPS), 0, 1)
    energy_t = np.clip(df['Energy'] / 2.0, 0, 1)
    control = df['ADV_S'] + df['JOIN_S'] + df['SCH_S']
    control_t = np.clip(1 - 1.6 * control / (df['DATA_S'] + df['DATA_R'] + control + EPS), 0, 1)
    df['Composite_Trust'] = np.round(0.5 * direct + 0.3 * control_t + 0.2 * energy_t, 4)
    df['Direct_Trust'], df['Energy_Trust'], df['Control_Trust'] = np.round(direct, 4), np.round(energy_t, 4), np.round(control_t, 4)
    return df


def score_terf(df, bundle):
    X = bundle['scaler'].transform(df[bundle['features']])
    proba = bundle['model'].predict_proba(X)
    classes = [bundle['classes'][int(c)] for c in bundle['model'].classes_]
    normal_col = classes.index('Normal')
    df['P_attack'] = 1.0 - proba[:, normal_col]
    df['TERF_attack'] = np.array(classes)[proba.argmax(1)] != 'Normal'


def at_terf_first_isolation(df, monitor_factory=None):
    """Window at which each node first reaches ISOLATION_CANDIDATE (inf if never)."""
    trust = AdaptiveTrustEngine(deviation_monitor=monitor_factory() if monitor_factory else None)
    decide = SecurityDecisionEngine()
    first = {}
    for node, w, p, c, d in df[['node', 'Window', 'P_attack', 'Composite_Trust', 'Direct_Trust']].itertuples(index=False):
        s = trust.update(node, min(1.0, max(0.0, p)), c, direct_trust=d)['Suspicion_Score']
        if decide.evaluate(node, s)['Security_State'] == 'ISOLATION_CANDIDATE' and node not in first:
            first[node] = w
    return pd.Series(first)


def temporal_stats(df):
    """Per node, per k: mean Direct_Trust over windows 1..k and EWMA(alpha=0.7) at k."""
    piv = df.pivot(index='node', columns='Window', values='Direct_Trust').to_numpy()
    mean_k = np.cumsum(piv, axis=1) / np.arange(1, WINDOWS + 1)
    ewma = np.empty_like(piv)
    ewma[:, 0] = piv[:, 0]
    for t in range(1, WINDOWS):
        ewma[:, t] = 0.7 * ewma[:, t - 1] + 0.3 * piv[:, t]
    return mean_k, ewma


def node_flags(df, first_iso, k):
    g = df[df['Window'] <= k].groupby('node')
    any_k = g['TERF_attack'].any()
    at_k = df[df['Window'] == k].set_index('node')['TERF_attack']
    return at_k.to_numpy(), any_k.to_numpy(), isolated_by(df, first_iso, k)


def isolated_by(df, first_iso, k):
    return pd.Series(df['node'].unique()).map(lambda n: first_iso.get(n, np.inf) <= k).to_numpy()


def main():
    warnings.filterwarnings('ignore', category=UserWarning)  # sklearn version-mismatch warning on load
    res_dir = os.path.abspath(os.path.join(HERE, '..', 'results'))
    bundle = joblib.load(os.path.join(res_dir, 'terf_model.joblib'))
    rng = np.random.default_rng(2027)
    t0 = time.time()

    cal = node_windows(N_NORMAL_CAL, 'Normal', None, rng)
    cal_mean, cal_ewma = temporal_stats(cal)
    thr_mean = np.quantile(cal_mean, TARGET_FPR, axis=0)   # flag if trust below the 1st percentile
    thr_ewma = np.quantile(cal_ewma, TARGET_FPR, axis=0)

    # Calibrate the AT-TERF trust-deviation monitor on the same Normal calibration nodes
    base = TrustDeviationMonitor.from_normal_trust(cal['Direct_Trust'].to_numpy())
    seqs = cal.sort_values(['node', 'Window']).groupby('node')['Direct_Trust'].apply(list).tolist()
    z_thr, cal_fpr = calibrate_z_threshold(seqs, base.baseline_mean, base.baseline_std, target_fpr=TARGET_FPR)
    monitor_factory = lambda: TrustDeviationMonitor(base.baseline_mean, base.baseline_std, z_thr)
    cal_piv = cal.pivot(index='node', columns='Window', values='Direct_Trust').to_numpy()
    cusum_k = 0.5 * base.baseline_std
    cusum_h, cusum_cal_fpr = calibrate_h(cal_piv, base.baseline_mean, cusum_k, TARGET_FPR)
    print(f"  CUSUM k {cusum_k:.4f}, calibrated h {cusum_h:.4f} (calibration node FPR {cusum_cal_fpr:.3%})")
    print(f"  deviation baseline mean {base.baseline_mean:.4f}, std {base.baseline_std:.4f}, "
          f"calibrated z threshold {z_thr:.3f} (calibration node FPR {cal_fpr:.3%}) ({time.time() - t0:.0f}s)")

    groups = [('Normal', None, N_NORMAL_EVAL)] + [('Grayhole', d, N_GRAY) for d in DROP_LEVELS]
    rows = []
    for kind, d, n in groups:
        df = node_windows(n, kind, d, rng)
        score_terf(df, bundle)
        first_iso = at_terf_first_isolation(df)
        first_iso_dev = at_terf_first_isolation(df, monitor_factory)
        mean_k, ewma = temporal_stats(df)
        piv = df.pivot(index='node', columns='Window', values='Direct_Trust').to_numpy()
        cusum_first, _ = first_alarm(piv, base.baseline_mean, cusum_k, cusum_h)
        for k in K_REPORT:
            at_k, any_k, iso = node_flags(df, first_iso, k)
            rows.append({
                'population': kind, 'drop_ratio': d if d is not None else np.nan, 'k_windows': k,
                'TERF (window k)': at_k.mean(), 'TERF (any of k)': any_k.mean(), 'AT-TERF': iso.mean(),
                'AT-TERF + deviation': isolated_by(df, first_iso_dev, k).mean(),
                'CUSUM (trust)': (cusum_first <= k).mean(),
                'Mean trust (k)': (mean_k[:, k - 1] < thr_mean[k - 1]).mean(),
                'EWMA trust (k)': (ewma[:, k - 1] < thr_ewma[k - 1]).mean(),
            })
        print(f"  {kind} {'' if d is None else d}: done ({time.time() - t0:.0f}s)")
    out = pd.DataFrame(rows)
    out.round(5).to_csv(os.path.join(res_dir, 'temporal_detectability.csv'), index=False)

    dets = ['TERF (window k)', 'TERF (any of k)', 'AT-TERF', 'AT-TERF + deviation', 'CUSUM (trust)', 'Mean trust (k)', 'EWMA trust (k)']
    fpr = out[out.population == 'Normal'].set_index('k_windows')[dets] * 100
    lines = [
        "=" * 78,
        "TEMPORAL DETECTABILITY OF LOW-RATE GRAYHOLE NODES",
        f"{N_NORMAL_EVAL} Normal + {N_GRAY} Grayhole nodes per drop level, {WINDOWS} windows each | model results/terf_model.joblib | {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Trust thresholds calibrated on {N_NORMAL_CAL} separate Normal nodes for a {TARGET_FPR:.0%} node-level false-alarm rate",
        f"AT-TERF deviation monitor: baseline {base.baseline_mean:.4f} +/- {base.baseline_std:.4f}, z threshold {z_thr:.3f}, window 20",
        f"CUSUM baseline: k = {cusum_k:.4f} (0.5 sigma0), h = {cusum_h:.4f}",
        "=" * 78,
        "",
        "NODE-LEVEL FALSE-ALARM RATE on Normal nodes (%), by windows observed k",
        fpr.round(2).to_string(),
        "",
    ]
    for k in (5, 10, 30):
        t = out[(out.population == 'Grayhole') & (out.k_windows == k)].set_index('drop_ratio')[dets] * 100
        lines += [f"NODE-LEVEL DETECTION RATE (%) after k = {k} windows", t.round(1).to_string(), ""]
    lines += [
        "NOTES",
        "  - The trust detectors use a single fixed threshold per k; the AT-TERF engine uses its",
        "    built-in thresholds (suspicion >= 0.50 for 3 consecutive windows).",
        "  - All data synthetic; Grayhole nodes drop each packet with probability d (binomial),",
        "    constant over time (no on/off behaviour).",
        "=" * 78,
    ]
    with open(os.path.join(res_dir, 'temporal_detectability_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("\n".join(lines))


if __name__ == '__main__':
    main()

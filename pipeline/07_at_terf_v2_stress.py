"""Stress test: original AT-TERF vs AT-TERF + calibrated trust deviation on simulator v2.

Simulator v2 (model_training/AT-TERF/sequence_simulator_v2.py) is the harder
temporal setting: per cluster, 4 randomly chosen malicious nodes start attacking
at a random window, half of them on/off (8 windows on, 8 off), and 7% of all
windows suffer interference with 20-55% loss even on honest nodes. The question
is whether the deviation monitor keeps false alarms low under interference.

Calibration (separate seed): baseline and z threshold are fitted on honest nodes
only (Is_Malicious_Node == 0), interference windows included.
Evaluation: (a) the original AT-TERF run (5 clusters, seed 2026) and
            (b) a larger run (60 clusters x 10 nodes, seed 2028).
Classifier: models/terf_wsn_model.joblib via TERFInference, as in evaluate_v2.py.

Writes NEW files only: results/at_terf_v2_stress.csv, results/at_terf_v2_stress_report.txt
"""

import contextlib
import io
import os
import sys
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score

HERE = os.path.dirname(os.path.abspath(__file__))
ATTERF = os.path.join(HERE, '..', 'model_training', 'AT-TERF')
sys.path.insert(0, ATTERF)
from adaptive_trust import AdaptiveTrustEngine              # noqa: E402
from security_decision import SecurityDecisionEngine        # noqa: E402
from sequence_simulator_v2 import generate_at_terf_v2       # noqa: E402
from terf_inference import TERFInference                    # noqa: E402
from trust_deviation import TrustDeviationMonitor, calibrate_z_threshold  # noqa: E402
sys.path.insert(0, HERE)
from cusum_baseline import calibrate_h, cusum_paths                       # noqa: E402

TARGET_FPR = 0.01


def run_engine(df, monitor_factory=None):
    trust = AdaptiveTrustEngine(deviation_monitor=monitor_factory() if monitor_factory else None)
    decide = SecurityDecisionEngine()
    states = []
    for node, p, c, d in df[['Node_ID', 'Attack_Probability', 'Composite_Trust', 'Direct_Trust']].itertuples(index=False):
        s = trust.update(node, min(1.0, max(0.0, p)), c, direct_trust=d)['Suspicion_Score']
        states.append(decide.evaluate(node, s)['Security_State'])
    return np.array(states)


def evaluate(df, states, label):
    df = df.assign(State=states)
    y = df['Is_Attack'].to_numpy()
    rows = []
    for rule, pred in (('any non-NORMAL state', states != 'NORMAL'), ('ISOLATION_CANDIDATE', states == 'ISOLATION_CANDIDATE')):
        rows.append({'engine': label, 'alert_rule': rule,
                     'precision': precision_score(y, pred, zero_division=0) * 100,
                     'recall': recall_score(y, pred, zero_division=0) * 100,
                     'f1': f1_score(y, pred, zero_division=0) * 100,
                     'record_fpr': (pred & (y == 0)).sum() / (y == 0).sum() * 100,
                     'fpr_interference_windows': (pred & (y == 0) & (df['Interference'] == 1)).sum()
                                                 / max(1, ((y == 0) & (df['Interference'] == 1)).sum()) * 100,
                     # split false positives: honest nodes vs. malicious nodes in an inactive (off / pre-attack) window
                     'fpr_honest_nodes': (pred & (df['Is_Malicious_Node'] == 0)).sum()
                                         / max(1, (df['Is_Malicious_Node'] == 0).sum()) * 100,
                     'fp_share_on_malicious_inactive': (pred & (y == 0) & (df['Is_Malicious_Node'] == 1)).sum()
                                                       / max(1, (pred & (y == 0)).sum()) * 100})
    # node level
    nodes = []
    for node, g in df.groupby('Node_ID'):
        mal = g['Is_Malicious_Node'].max() == 1
        iso = g[g['State'] == 'ISOLATION_CANDIDATE']
        start = g['Attack_Start_Window'].max()
        nodes.append({'mal': mal, 'attack': g.loc[g['Is_Attack'] == 1, 'Attack_Type'].iloc[0] if mal and g['Is_Attack'].any() else 'Normal',
                      'flagged': len(iso) > 0,
                      'flagged_before_attack': mal and len(iso[iso['Window'] < start]) > 0,
                      'delay': (iso[iso['Window'] >= start]['Window'].min() - start) if mal and len(iso[iso['Window'] >= start]) else np.nan})
    n = pd.DataFrame(nodes)
    node_summary = {
        'engine': label,
        'malicious_nodes': int(n.mal.sum()), 'malicious_flagged': int(n[n.mal].flagged.sum()),
        'median_delay_windows': float(n[n.mal].delay.median()),
        'honest_nodes': int((~n.mal).sum()), 'honest_flagged': int(n[~n.mal].flagged.sum()),
        'malicious_flagged_before_attack_start': int(n.flagged_before_attack.sum()),
        'per_attack_flagged': n[n.mal].groupby('attack').flagged.agg(lambda s: f"{int(s.sum())}/{len(s)}").to_dict(),
    }
    return rows, node_summary


def terf_scores(df, terf):
    with contextlib.redirect_stdout(io.StringIO()):
        pred = terf.predict(df)
    df = df.copy()
    df['Attack_Probability'] = [p['Attack_Probability'] for p in pred]
    return df.sort_values(['Node_ID', 'Window']).reset_index(drop=True)


def main():
    warnings.filterwarnings('ignore', category=UserWarning)
    res_dir = os.path.abspath(os.path.join(HERE, '..', 'results'))
    t0 = time.time()
    with contextlib.redirect_stdout(io.StringIO()):
        terf = TERFInference()

    cal = generate_at_terf_v2(num_clusters=60, nodes_per_cluster=10, windows=150, seed=2027)
    honest = cal[cal['Is_Malicious_Node'] == 0].sort_values(['Node_ID', 'Window'])
    base = TrustDeviationMonitor.from_normal_trust(honest['Direct_Trust'].to_numpy())
    seqs = honest.groupby('Node_ID')['Direct_Trust'].apply(list).tolist()
    z_thr, cal_fpr = calibrate_z_threshold(seqs, base.baseline_mean, base.baseline_std, target_fpr=TARGET_FPR)
    factory = lambda: TrustDeviationMonitor(base.baseline_mean, base.baseline_std, z_thr)
    cusum_k = 0.5 * base.baseline_std
    honest_piv = honest.pivot(index='Node_ID', columns='Window', values='Direct_Trust').to_numpy()
    cusum_h, cusum_cal = calibrate_h(honest_piv, base.baseline_mean, cusum_k, TARGET_FPR)
    print(f"      CUSUM baseline: k {cusum_k:.4f}, h {cusum_h:.4f} (calibration node FPR {cusum_cal:.2%})")
    print(f"[1/3] calibration: {len(seqs)} honest nodes x 150 windows; baseline {base.baseline_mean:.4f} +/- "
          f"{base.baseline_std:.4f}; z threshold {z_thr:.3f} (calibration node FPR {cal_fpr:.2%}) ({time.time() - t0:.0f}s)")

    all_rows, all_nodes = [], []
    for name, kwargs in (('original v2 run (5 clusters, seed 2026)', dict(num_clusters=5, seed=2026)),
                         ('large v2 run (60 clusters, seed 2028)', dict(num_clusters=60, seed=2028))):
        df = terf_scores(generate_at_terf_v2(nodes_per_cluster=10, windows=150, **kwargs), terf)
        for label, fac in (('AT-TERF (original)', None), ('AT-TERF + deviation', factory)):
            rows, nodes = evaluate(df, run_engine(df, fac), label)
            for r in rows:
                r['dataset'] = name
            nodes['dataset'] = name
            all_rows += rows
            all_nodes.append(nodes)
        # CUSUM baseline: a window is flagged while the node's CUSUM statistic is >= h
        piv = df.pivot(index='Node_ID', columns='Window', values='Direct_Trust')
        flags = pd.DataFrame(cusum_paths(piv.to_numpy(), base.baseline_mean, cusum_k) >= cusum_h,
                             index=piv.index, columns=piv.columns).stack()
        states = np.where(flags.reindex(pd.MultiIndex.from_frame(df[['Node_ID', 'Window']])).to_numpy(),
                          'ISOLATION_CANDIDATE', 'NORMAL')
        rows, nodes = evaluate(df, states, 'CUSUM (trust) alone')
        rows = [r for r in rows if r['alert_rule'] == 'ISOLATION_CANDIDATE']
        for r in rows:
            r['dataset'] = name
            r['alert_rule'] = 'CUSUM alarm (S >= h)'
        nodes['dataset'] = name
        all_rows += rows
        all_nodes.append(nodes)
        print(f"[2/3] {name}: done ({time.time() - t0:.0f}s)")

    rec = pd.DataFrame(all_rows)
    nodes = pd.DataFrame(all_nodes)
    rec.round(3).to_csv(os.path.join(res_dir, 'at_terf_v2_stress.csv'), index=False)
    lines = [
        "=" * 78, "AT-TERF STRESS TEST ON SIMULATOR v2 (on/off attackers, 7% interference windows)",
        f"{time.strftime('%Y-%m-%d %H:%M:%S')} | classifier models/terf_wsn_model.joblib",
        f"Deviation monitor: baseline {base.baseline_mean:.4f} +/- {base.baseline_std:.4f}, z threshold {z_thr:.3f}, "
        f"window 20, calibrated on {len(seqs)} honest nodes (seed 2027) for {TARGET_FPR:.0%} node FPR",
        f"CUSUM baseline: k = {cusum_k:.4f} (0.5 sigma0), h = {cusum_h:.4f}, same calibration nodes and target", "=" * 78, "",
        "RECORD LEVEL (%)",
        rec[['dataset', 'engine', 'alert_rule', 'precision', 'recall', 'f1', 'record_fpr', 'fpr_honest_nodes',
             'fp_share_on_malicious_inactive', 'fpr_interference_windows']].round(2).to_string(index=False),
        "", "NODE LEVEL",
        nodes[['dataset', 'engine', 'malicious_flagged', 'malicious_nodes', 'median_delay_windows', 'honest_flagged',
               'honest_nodes', 'malicious_flagged_before_attack_start', 'per_attack_flagged']].to_string(index=False),
        "", "Note: v2 Grayhole drops 25-75% per active window; it does not contain low-rate attackers (see pipeline/06).",
        "=" * 78,
    ]
    with open(os.path.join(res_dir, 'at_terf_v2_stress_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("[3/3]\n" + "\n".join(lines))


if __name__ == '__main__':
    main()

"""Sensitivity of the detectability results to the honest-loss assumption.

Why: honest (Normal) per-window packet loss is modelled as Beta(1.5, 20)
(mean ~7%). Those parameters are a hand-set modelling assumption, not fitted to
measured traces. The paper's detectability numbers (single-window floor, AT-TERF
catching 15% droppers) depend on how noisy honest nodes are. This script reruns
the key experiments under five honest-loss settings and checks which
conclusions survive.

Settings (all Beta, i.e. a loss fraction in [0, 1]):
  low     Beta(1.5, 48.5)  mean 3%   cleaner links
  base    Beta(1.5, 20)    mean 7%   the setting used everywhere else
  high    Beta(1.5, 10)    mean 13%  noisier links
  narrow  Beta(6, 80)      mean 7%   same mean, honest nodes vary less
  wide    Beta(1, 13.3)    mean 7%   same mean, honest nodes vary more
  harsh20 Beta(1.5, 6)     mean 20%  harsh links
  harsh30 Beta(1.5, 3.5)   mean 30%  very harsh links
The range 3-30% spans the link loss measured on real motes, from benign
outdoor to harsh indoor environments (Zhao & Govindan, SenSys 2003: indoors
"fully half of the links experienced more than 10% packet loss, and a third
more than 30%").

For each setting:
  1. Single window (as pipeline/04): the Normal rows of the synthetic dataset
     get new loss values from the setting (everything else unchanged), TERF is
     retrained on the seed-42 training split, and the best single-window rule
     (drop ratio above the 99th percentile of Normal training rows, 1% FPR) is
     refitted. Both are tested on fresh fixed-rate Grayhole rows.
  2. Temporal (as pipeline/06): honest nodes are simulated over 30 windows
     with the setting's loss; the AT-TERF deviation monitor and CUSUM are
     recalibrated on separate honest nodes for a 1% node-level false-alarm rate
     and tested on constant-rate Grayhole nodes.

Writes NEW files only:
  results/noise_sensitivity.csv          long format, one row per setting x experiment x detector x level
  results/noise_sensitivity_report.txt
"""

import importlib.util
import os
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler

HERE = os.path.dirname(os.path.abspath(__file__))
RES_DIR = os.path.abspath(os.path.join(HERE, '..', 'results'))


def _load(name, file):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


p04 = _load('p04', '04_detectability_curve.py')
p06 = _load('p06', '06_temporal_detectability.py')   # also puts AT-TERF modules on sys.path
from trust_deviation import TrustDeviationMonitor, calibrate_z_threshold  # noqa: E402
from cusum_baseline import calibrate_h, first_alarm                        # noqa: E402

SETTINGS = [
    ('low', 1.5, 48.5),
    ('base', 1.5, 20.0),
    ('high', 1.5, 10.0),
    ('narrow', 6.0, 80.0),
    ('wide', 1.0, 13.3),
    ('harsh20', 1.5, 6.0),
    ('harsh30', 1.5, 3.5),
]
SW_LEVELS = [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.28, 0.30, 0.35, 0.40,
             0.50, 0.60, 0.70, 0.80]
SW_SEEDS, SW_N = [0, 1, 2], 2000
T_LEVELS = [0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.25, 0.30, 0.40, 0.50, 0.60]
T_K = [10, 30]
N_CAL, N_EVAL, N_GRAY = 2000, 2000, 500
TARGET_FPR = 0.01


def beta_stats(a, b):
    mean = a / (a + b)
    sd = np.sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))
    return mean, sd


def single_window(name, a, b, base_df, gray_sets):
    """Resample honest loss, retrain TERF, refit the 1%-FPR drop-ratio rule, score Grayhole rows."""
    rng = np.random.default_rng(900 + SETTINGS.index((name, a, b)))
    df = base_df.copy()
    normal = df['Attack_Type'] == 'Normal'
    ratio = rng.beta(a, b, size=int(normal.sum()))
    data_r = df.loc[normal, 'DATA_R'].to_numpy()
    df.loc[normal, 'DATA_D'] = np.round(data_r * ratio).astype(int)          # as pipeline/01
    df.loc[normal, 'DATA_F'] = np.maximum(0, data_r - df.loc[normal, 'DATA_D'].to_numpy())
    p04.add_trust(df)

    y = df['Attack_Type'].to_numpy()
    tr, te = train_test_split(np.arange(len(df)), test_size=0.20, random_state=42, stratify=y)
    train, test = df.iloc[tr], df.iloc[te]
    feats = p04.MODELS['TERF']
    scaler = StandardScaler().fit(train[feats])
    rf = RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=-1, random_state=42)
    rf.fit(scaler.transform(train[feats]), y[tr])
    thr = float(train.loc[train['Attack_Type'] == 'Normal', 'Drop_Ratio'].quantile(0.99))

    def flag(frame):
        terf = rf.predict(scaler.transform(frame[feats])) != 'Normal'
        rule = (frame['Drop_Ratio'] > thr).to_numpy()
        return terf, rule

    normal_test = test[test['Attack_Type'] == 'Normal']
    fpr_terf, fpr_rule = (f.mean() for f in flag(normal_test))
    rows = [dict(setting=name, experiment='single_window', detector=d, metric='normal_fpr', level=np.nan, value=v)
            for d, v in (('TERF', fpr_terf), ('Best 1-window rule', fpr_rule))]
    for level in SW_LEVELS:
        hits = np.array([[f.mean() for f in flag(g)] for g in gray_sets[level]])   # seeds x 2
        for j, d in enumerate(('TERF', 'Best 1-window rule')):
            rows.append(dict(setting=name, experiment='single_window', detector=d, metric='detection',
                             level=level, value=float(hits[:, j].mean())))
    return rows, rf, scaler, feats, thr


def score_terf(df, rf, scaler, feats):
    proba = rf.predict_proba(scaler.transform(df[feats]))
    classes = list(rf.classes_)
    df['P_attack'] = 1.0 - proba[:, classes.index('Normal')]
    df['TERF_attack'] = np.array(classes)[proba.argmax(1)] != 'Normal'


def temporal(name, a, b, rf, scaler, feats):
    rng = np.random.default_rng(2027 + SETTINGS.index((name, a, b)))
    cal = p06.node_windows(N_CAL, 'Normal', None, rng, loss_ab=(a, b))
    base = TrustDeviationMonitor.from_normal_trust(cal['Direct_Trust'].to_numpy())
    seqs = cal.sort_values(['node', 'Window']).groupby('node')['Direct_Trust'].apply(list).tolist()
    z_thr, _ = calibrate_z_threshold(seqs, base.baseline_mean, base.baseline_std, target_fpr=TARGET_FPR)
    factory = lambda: TrustDeviationMonitor(base.baseline_mean, base.baseline_std, z_thr)
    cal_piv = cal.pivot(index='node', columns='Window', values='Direct_Trust').to_numpy()
    ck = 0.5 * base.baseline_std
    ch, _ = calibrate_h(cal_piv, base.baseline_mean, ck, TARGET_FPR)

    rows = []
    for kind, d, n in [('Normal', None, N_EVAL)] + [('Grayhole', d, N_GRAY) for d in T_LEVELS]:
        df = p06.node_windows(n, kind, d, rng, loss_ab=(a, b))
        score_terf(df, rf, scaler, feats)
        first_dev = p06.at_terf_first_isolation(df, factory)
        piv = df.pivot(index='node', columns='Window', values='Direct_Trust').to_numpy()
        cusum_first, _ = first_alarm(piv, base.baseline_mean, ck, ch)
        for k in T_K:
            any_k = df[df['Window'] <= k].groupby('node')['TERF_attack'].any().to_numpy()
            vals = {
                'TERF (any of k)': any_k.mean(),
                'AT-TERF + deviation': p06.isolated_by(df, first_dev, k).mean(),
                'CUSUM (trust)': (cusum_first <= k).mean(),
            }
            for det, v in vals.items():
                rows.append(dict(setting=name, experiment=f'temporal_k{k}', detector=det,
                                 metric='normal_fpr' if kind == 'Normal' else 'detection',
                                 level=np.nan if d is None else d, value=float(v)))
    return rows, z_thr


def level_at(df, target):
    """Smallest drop level where detection reaches target (linear interpolation)."""
    d = df.sort_values('level')
    return p04.level_at(list(d['level']), list(d['value']), target)


def main():
    warnings.filterwarnings('ignore', category=UserWarning)
    t0 = time.time()
    base_df = pd.read_csv(os.path.join(RES_DIR, 'wsn_attack_simulation.csv'))
    gray_sets = {lv: [p04.grayhole_rows(lv, SW_N, seed=10_000 + s * 100 + int(lv * 1000)) for s in SW_SEEDS]
                 for lv in SW_LEVELS}
    rows, notes = [], []
    for name, a, b in SETTINGS:
        r1, rf, scaler, feats, thr = single_window(name, a, b, base_df, gray_sets)
        print(f"  {name}: single window done, rule threshold {thr:.3f} ({time.time() - t0:.0f}s)")
        r2, z_thr = temporal(name, a, b, rf, scaler, feats)
        print(f"  {name}: temporal done, z threshold {z_thr:.3f} ({time.time() - t0:.0f}s)")
        rows += r1 + r2
        notes.append((name, a, b, thr, z_thr))
    out = pd.DataFrame(rows)
    out.round(5).to_csv(os.path.join(RES_DIR, 'noise_sensitivity.csv'), index=False)

    # ---------------- report ----------------
    det = out[out.metric == 'detection']
    fpr = out[out.metric == 'normal_fpr']
    head = []
    for name, a, b, thr, z_thr in notes:
        m, sd = beta_stats(a, b)
        p99 = float(np.quantile(np.random.default_rng(1).beta(a, b, 1_000_000), 0.99))
        head.append({'setting': name, 'Beta(a, b)': f'({a:g}, {b:g})', 'mean %': round(m * 100, 1),
                     'sd %': round(sd * 100, 1), '99th pct %': round(p99 * 100, 1),
                     '1-window rule thr %': round(thr * 100, 1), 'deviation z*': round(z_thr, 2)})
    head = pd.DataFrame(head).set_index('setting')

    order = [s[0] for s in SETTINGS]

    def table(exp, metric_df, level=None, scale=100):
        t = metric_df[metric_df.experiment == exp]
        if level is not None:
            t = t[np.isclose(t.level, level)]
        return (t.pivot(index='setting', columns='detector', values='value').reindex(order) * scale).round(1)

    floors = []
    for exp, dets in (('single_window', ['TERF', 'Best 1-window rule']),
                      ('temporal_k10', ['AT-TERF + deviation', 'CUSUM (trust)', 'TERF (any of k)']),
                      ('temporal_k30', ['AT-TERF + deviation', 'CUSUM (trust)'])):
        for s in order:
            m = beta_stats(*[x for x in SETTINGS if x[0] == s][0][1:])[0]
            for d in dets:
                sub = det[(det.experiment == exp) & (det.setting == s) & (det.detector == d)]
                d50, d90 = level_at(sub, 0.5), level_at(sub, 0.9)
                floors.append({'experiment': exp, 'setting': s, 'detector': d,
                               'drop @50% %': round(d50 * 100, 1), 'drop @90% %': round(d90 * 100, 1),
                               'gap above honest mean @90% (pts)': round((d90 - m) * 100, 1)})
    floors = pd.DataFrame(floors)

    lines = [
        "=" * 92,
        "SENSITIVITY TO THE HONEST-LOSS ASSUMPTION (Normal loss ~ Beta(a, b))",
        f"{time.strftime('%Y-%m-%d %H:%M:%S')} | synthetic data only | targets: 1% false alarms (rule: per row; temporal: per node)",
        "=" * 92, "",
        "SETTINGS", head.to_string(), "",
        "NORMAL FALSE-ALARM RATE (%)",
        "  single window (TERF retrained per setting; rule refitted at the 99th percentile):",
        table('single_window', fpr).to_string(), "",
        "  temporal, node level after 10 / 30 windows (deviation and CUSUM recalibrated per setting;",
        "  TERF (any of k) is not recalibrated):",
        table('temporal_k10', fpr).to_string(), "",
        table('temporal_k30', fpr).to_string(), "",
        "DETECTION OF A 15% DROPPER (%)",
        "  single window:", table('single_window', det, 0.15).to_string(), "",
        "  temporal, after 10 windows:", table('temporal_k10', det, 0.15).to_string(), "",
        "DROP RATE NEEDED FOR 50% / 90% DETECTION, and how far above the honest mean loss that is",
        floors.to_string(index=False), "",
        "READING GUIDE",
        "  - 'gap above honest mean' asks whether the detectable floor simply tracks the noise level.",
        "  - Settings change only honest loss; Grayhole training rows (28-62%) are unchanged.",
        "=" * 92,
    ]
    with open(os.path.join(RES_DIR, 'noise_sensitivity_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("\n".join(lines))
    print(f"done in {time.time() - t0:.0f}s")


if __name__ == '__main__':
    main()

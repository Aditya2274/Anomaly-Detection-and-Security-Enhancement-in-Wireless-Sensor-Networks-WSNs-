"""Grayhole detectability curve.

Question: how subtle can a Grayhole attacker be before each detector misses it?

Models are trained on the standard training split (seed 42, same as pipeline/02).
They are then tested on fresh Grayhole nodes that drop each transit packet with
a FIXED probability d (2% ... 60%, binomial), with all other fields drawn from
the same distributions as the Grayhole branch of
pipeline/01_simulate_wsn_traffic.py. The false-alarm rate is measured on the held-out Normal test rows.

Detectors
  Std RF          : 15 raw features
  RF + DropRatio  : 15 raw + DATA_D / DATA_R
  TERF            : 15 raw + 4 trust scores
  Rule DT<0.75    : flag if Direct_Trust < 0.75 (single-threshold baseline)
  Best 1-window rule : flag if the drop ratio exceeds the 99th percentile of
                    Normal training rows, i.e. the best any detector that sees a
                    single window's forwarding ratio can do at a 1% false-alarm rate

Writes NEW files only:
  results/detectability_curve.csv     per drop level x model x seed
  results/detectability_summary.csv   mean/std across seeds
  results/detectability_report.txt
"""

import os
import time

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split

RAW = [
    'Is_CH', 'who_CH', 'Dist_To_CH', 'Rank',
    'ADV_S', 'ADV_R', 'JOIN_S', 'JOIN_R', 'SCH_S', 'SCH_R',
    'DATA_S', 'DATA_R', 'DATA_F', 'DATA_D', 'Energy',
]
TRUST = ['Direct_Trust', 'Energy_Trust', 'Control_Trust', 'Composite_Trust']
MODELS = {
    'Std RF': RAW,
    'RF + DropRatio': RAW + ['Drop_Ratio'],
    'TERF': RAW + TRUST,
}
RULE = 'Rule DT<0.75'
ORACLE = 'Best 1-window rule'   # drop-ratio threshold at the 99th percentile of training Normal rows (1% FPR)
DROP_LEVELS = [0.02, 0.05, 0.08, 0.10, 0.12, 0.15, 0.18, 0.20, 0.22, 0.25, 0.28, 0.30, 0.35, 0.40, 0.50, 0.60]
SEEDS = [0, 1, 2, 3, 4]
N_PER_LEVEL = 2000
EPS = 1e-4
CLUSTER_CH = {1: 10, 2: 30, 3: 50, 4: 70, 5: 90}


def grayhole_rows(drop_ratio, n, seed):
    """Grayhole rows as in pipeline/01 (lines 41-57, 74-79, 126-159) with a fixed drop ratio."""
    rng = np.random.default_rng(seed)
    node_id = rng.integers(1, 101, size=n)
    rng.uniform(1.0, 3600.0, size=n)            # Time (unused, keeps the draw order)
    rng.choice([0, 1], size=n, p=[0.85, 0.15])  # Is_CH (overwritten below, as in pipeline/01)
    rng.integers(1, 15, size=n)                 # who_CH (overwritten below)
    dist = rng.uniform(5.0, 90.0, size=n)
    rank = rng.integers(1, 6, size=n)
    data_s = rng.integers(10, 80, size=n)
    data_r = rng.integers(30, 220, size=n)
    adv_s = rng.integers(1, 6, size=n)
    adv_r = rng.integers(4, 28, size=n)
    join_s = rng.integers(1, 5, size=n)
    join_r = rng.integers(2, 12, size=n)
    sch_s = rng.integers(1, 6, size=n)
    sch_r = rng.integers(1, 6, size=n)
    energy_base = rng.uniform(0.7, 2.0, size=n)
    data_d = rng.binomial(data_r, drop_ratio)   # each packet dropped independently with probability d
    data_f = np.maximum(0, data_r - data_d)
    energy = np.round(np.clip(energy_base - rng.uniform(0.05, 0.20, size=n), 0.1, 2.0), 4)

    df = pd.DataFrame({
        'Dist_To_CH': np.round(dist, 2), 'Rank': rank,
        'ADV_S': adv_s, 'ADV_R': adv_r, 'JOIN_S': join_s, 'JOIN_R': join_r,
        'SCH_S': sch_s, 'SCH_R': sch_r, 'DATA_S': data_s, 'DATA_R': data_r,
        'DATA_F': data_f, 'DATA_D': data_d, 'Energy': energy,
    })
    cluster = (node_id - 1) // 20 + 1
    df['who_CH'] = pd.Series(cluster).map(CLUSTER_CH).to_numpy()
    df['Is_CH'] = (node_id == df['who_CH']).astype(int)
    add_trust(df)
    return df


def add_trust(df):
    """Trust scores exactly as pipeline/01 lines 129-152."""
    direct = np.clip(df['DATA_F'] / (df['DATA_R'] + EPS), 0.0, 1.0)
    energy_t = np.clip(df['Energy'] / 2.0, 0.0, 1.0)
    control = df['ADV_S'] + df['JOIN_S'] + df['SCH_S']
    total = df['DATA_S'] + df['DATA_R'] + control + EPS
    control_t = np.clip(1.0 - (control / total) * 1.6, 0.0, 1.0)
    df['Composite_Trust'] = np.round(0.50 * direct + 0.30 * control_t + 0.20 * energy_t, 4)
    df['Direct_Trust'] = np.round(direct, 4)
    df['Energy_Trust'] = np.round(energy_t, 4)
    df['Control_Trust'] = np.round(control_t, 4)
    df['Drop_Ratio'] = df['DATA_D'] / (df['DATA_R'] + EPS)


def level_at(levels, rates, target=0.5):
    """Smallest drop ratio where detection reaches `target` (linear interpolation)."""
    for i, r in enumerate(rates):
        if r >= target:
            if i == 0:
                return levels[0]
            x0, x1, y0, y1 = levels[i - 1], levels[i], rates[i - 1], rates[i]
            return x0 + (target - y0) * (x1 - x0) / (y1 - y0)
    return float('nan')


def main():
    res_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results'))
    df = pd.read_csv(os.path.join(res_dir, 'wsn_attack_simulation.csv'))
    df['Drop_Ratio'] = df['DATA_D'] / (df['DATA_R'] + EPS)
    y = df['Attack_Type'].to_numpy()
    tr, te = train_test_split(np.arange(len(df)), test_size=0.20, random_state=42, stratify=y)
    train, test = df.iloc[tr], df.iloc[te]
    normal_test = test[test['Attack_Type'] == 'Normal']
    print(f"[1/3] Train {len(train):,} rows; Normal test rows for FPR: {len(normal_test):,}")

    models = {}
    for name, cols in MODELS.items():
        models[name] = RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=-1, random_state=42).fit(train[cols], y[tr])

    oracle_thr = float(train[train['Attack_Type'] == 'Normal']['Drop_Ratio'].quantile(0.99))
    print(f"      best single-window rule: drop ratio > {oracle_thr:.4f} (99th pct of Normal training rows)")

    def predict_attack(name, frame):
        if name == RULE:
            return (frame['Direct_Trust'] < 0.75).to_numpy(), None
        if name == ORACLE:
            return (frame['Drop_Ratio'] > oracle_thr).to_numpy(), None
        p = models[name].predict(frame[MODELS[name]])
        return p != 'Normal', p == 'Grayhole'

    fpr = {n: float(predict_attack(n, normal_test)[0].mean()) for n in list(MODELS) + [RULE, ORACLE]}

    # Share of genuine Normal rows whose drop ratio is at least each level (overlap context)
    normal_all = df[df['Attack_Type'] == 'Normal']['Drop_Ratio']
    rows = []
    t0 = time.time()
    for level in DROP_LEVELS:
        for seed in SEEDS:
            gh = grayhole_rows(level, N_PER_LEVEL, seed=10_000 + seed * 100 + int(level * 1000))
            for name in list(MODELS) + [RULE, ORACLE]:
                attack, as_gray = predict_attack(name, gh)
                rows.append({
                    'drop_ratio': level, 'seed': seed, 'model': name,
                    'detected_as_attack': attack.mean(),
                    'detected_as_grayhole': as_gray.mean() if as_gray is not None else np.nan,
                })
    curve = pd.DataFrame(rows)
    print(f"[2/3] Scored {len(DROP_LEVELS)} drop levels x {len(SEEDS)} seeds x {N_PER_LEVEL} rows ({time.time() - t0:.0f}s)")

    summary = (curve.groupby(['model', 'drop_ratio'])[['detected_as_attack', 'detected_as_grayhole']]
               .agg(['mean', 'std']).reset_index())
    summary.columns = ['model', 'drop_ratio', 'attack_mean', 'attack_std', 'grayhole_mean', 'grayhole_std']
    summary['normal_rows_with_drop_ge_level'] = summary['drop_ratio'].map(lambda l: (normal_all >= l).mean())

    curve.round(5).to_csv(os.path.join(res_dir, 'detectability_curve.csv'), index=False)
    summary.round(5).to_csv(os.path.join(res_dir, 'detectability_summary.csv'), index=False)

    order = list(MODELS) + [RULE, ORACLE]
    pivot = summary.pivot(index='drop_ratio', columns='model', values='attack_mean')[order] * 100
    d50 = {n: level_at(DROP_LEVELS, list(pivot[n] / 100), 0.5) for n in order}
    d90 = {n: level_at(DROP_LEVELS, list(pivot[n] / 100), 0.9) for n in order}

    # Paired comparison of TERF vs Std RF over all (level, seed) cells in the hard zone
    hard = curve[(curve.drop_ratio >= 0.10) & (curve.drop_ratio <= 0.30)]
    a = hard[hard.model == 'TERF'].sort_values(['drop_ratio', 'seed'])['detected_as_attack'].to_numpy()
    b_ = hard[hard.model == 'Std RF'].sort_values(['drop_ratio', 'seed'])['detected_as_attack'].to_numpy()
    w = stats.wilcoxon(a, b_) if np.any(a != b_) else None

    lines = [
        "=" * 72,
        "GRAYHOLE DETECTABILITY CURVE",
        f"Training data: results/wsn_attack_simulation.csv seed-42 train split (synthetic) | {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"Test: {N_PER_LEVEL} fresh Grayhole rows per drop level per seed, {len(SEEDS)} seeds",
        "=" * 72,
        "",
        "Detection rate (% of Grayhole rows flagged as ANY attack), mean over seeds",
        pivot.round(1).to_string(),
        "",
        "Normal false-alarm rate on held-out Normal rows (%): " + ", ".join(f"{n} {fpr[n] * 100:.2f}" for n in order),
        "",
        "Drop ratio at which detection reaches 50% / 90%:",
    ] + [f"  {n:15s} {d50[n]:.3f} / {d90[n]:.3f}" for n in order] + [
        "",
        "Training data contained Grayhole drop ratios 0.28-0.62 only; Normal loss ~ Beta(1.5, 20).",
        "Share of Normal rows with drop ratio >= level: " + ", ".join(
            f"{l:.2f}:{(normal_all >= l).mean() * 100:.1f}%" for l in [0.10, 0.15, 0.20, 0.25, 0.30]),
        "",
        f"TERF vs Std RF in the 0.10-0.30 zone ({len(a)} paired level x seed cells): "
        f"mean diff {np.mean(a - b_) * 100:+.2f} pp" + (f", Wilcoxon p = {w.pvalue:.3g}" if w else ", identical"),
        "=" * 72,
    ]
    with open(os.path.join(res_dir, 'detectability_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("[3/3] " + "\n".join(lines))


if __name__ == '__main__':
    main()

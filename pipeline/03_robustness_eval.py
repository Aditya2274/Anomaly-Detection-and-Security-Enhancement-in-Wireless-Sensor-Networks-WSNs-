"""TERF robustness & significance evaluation.

Answers: is TERF's gain over a raw-feature Random Forest larger than the noise
from a single train/test split?

Runs on the existing dataset (results/wsn_attack_simulation.csv) and writes NEW
files only; it never overwrites the outputs of 02_train_and_evaluate_terf.py.

1. Seed-42 split (identical to pipeline/02): retrain Std RF and TERF, then an
   exact McNemar test on their paired test-set errors.
2. Repeated stratified 5-fold CV (10 repeats = 50 folds), the same folds for
   every model, comparing:
     - Std RF        : 15 raw network features
     - RF + DropRatio: 15 raw features + DATA_D / DATA_R (ablation: is one
                       ratio feature enough?)
     - TERF          : 15 raw features + 4 trust scores
   Paired tests per metric: Wilcoxon signed-rank and the Nadeau-Bengio
   corrected resampled t-test (folds overlap, so a plain t-test is too
   optimistic).

Outputs (results/):
  robustness_fold_metrics.csv, robustness_summary.csv,
  robustness_significance.csv, robustness_report.txt
"""

import os
import time

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import RepeatedStratifiedKFold, train_test_split
from sklearn.preprocessing import LabelEncoder

RAW = [
    'Is_CH', 'who_CH', 'Dist_To_CH', 'Rank',
    'ADV_S', 'ADV_R', 'JOIN_S', 'JOIN_R', 'SCH_S', 'SCH_R',
    'DATA_S', 'DATA_R', 'DATA_F', 'DATA_D', 'Energy',
]
TRUST = ['Direct_Trust', 'Energy_Trust', 'Control_Trust', 'Composite_Trust']
FEATURE_SETS = {
    'Std RF': RAW,
    'RF + DropRatio': RAW + ['Drop_Ratio'],
    'TERF': RAW + TRUST,
}
N_SPLITS, N_REPEATS = 5, 10


def make_rf(seed):
    # Same hyperparameters as pipeline/02. Trees are scale-invariant, so no scaler.
    return RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=-1, random_state=seed)


def fold_metrics(y_true, y_pred, grayhole, normal):
    return {
        'accuracy': accuracy_score(y_true, y_pred) * 100,
        'macro_f1': f1_score(y_true, y_pred, average='macro') * 100,
        'grayhole_recall': recall_score(y_true == grayhole, y_pred == grayhole) * 100,
        'normal_fpr': ((y_pred != normal) & (y_true == normal)).sum() / (y_true == normal).sum() * 100,
    }


def corrected_ttest(diffs, n_train, n_test):
    """Nadeau & Bengio (2003) corrected resampled t-test for repeated CV."""
    d = np.asarray(diffs, dtype=float)
    k = len(d)
    var = d.var(ddof=1)
    if var == 0:
        return float('nan'), float('nan')
    t = d.mean() / np.sqrt((1.0 / k + n_test / n_train) * var)
    p = 2 * stats.t.sf(abs(t), df=k - 1)
    return t, p


def main():
    res_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results'))
    df = pd.read_csv(os.path.join(res_dir, 'wsn_attack_simulation.csv'))
    df['Drop_Ratio'] = df['DATA_D'] / (df['DATA_R'] + 1e-4)

    le = LabelEncoder()
    y = le.fit_transform(df['Attack_Type'])
    grayhole = int(np.where(le.classes_ == 'Grayhole')[0][0])
    normal = int(np.where(le.classes_ == 'Normal')[0][0])
    print(f"[1/3] Loaded {len(df):,} rows, classes: {list(le.classes_)}")

    # ---------- 1. McNemar on the pipeline/02 split ----------
    tr, te = train_test_split(np.arange(len(df)), test_size=0.20, random_state=42, stratify=y)
    preds = {}
    for name in ('Std RF', 'TERF'):
        m = make_rf(42).fit(df.iloc[tr][FEATURE_SETS[name]], y[tr])
        preds[name] = m.predict(df.iloc[te][FEATURE_SETS[name]])
    ok_rf = preds['Std RF'] == y[te]
    ok_terf = preds['TERF'] == y[te]
    b = int((ok_rf & ~ok_terf).sum())   # RF right, TERF wrong
    c = int((~ok_rf & ok_terf).sum())   # TERF right, RF wrong
    mcnemar_p = stats.binomtest(b, b + c, 0.5).pvalue if b + c else 1.0
    split42 = {n: fold_metrics(y[te], p, grayhole, normal) for n, p in preds.items()}
    print(f"[2/3] Seed-42 split McNemar: RF-only-correct={b}, TERF-only-correct={c}, exact p={mcnemar_p:.4g}")

    # ---------- 2. Repeated stratified CV ----------
    rskf = RepeatedStratifiedKFold(n_splits=N_SPLITS, n_repeats=N_REPEATS, random_state=2026)
    rows = []
    t0 = time.time()
    for fold, (tr_i, te_i) in enumerate(rskf.split(df, y)):
        for name, cols in FEATURE_SETS.items():
            m = make_rf(fold).fit(df.iloc[tr_i][cols], y[tr_i])
            p = m.predict(df.iloc[te_i][cols])
            rows.append({'fold': fold, 'repeat': fold // N_SPLITS, 'model': name,
                         **fold_metrics(y[te_i], p, grayhole, normal)})
        if (fold + 1) % 10 == 0:
            print(f"      {fold + 1}/{N_SPLITS * N_REPEATS} folds ({time.time() - t0:.0f}s)")
    folds = pd.DataFrame(rows)
    n_test = len(df) // N_SPLITS
    n_train = len(df) - n_test

    metrics = ['accuracy', 'macro_f1', 'grayhole_recall', 'normal_fpr']
    summary = folds.groupby('model')[metrics].agg(['mean', 'std']).round(3)
    summary = summary.reindex(list(FEATURE_SETS))

    sig_rows = []
    for other in ('Std RF', 'RF + DropRatio'):
        for metric in metrics:
            a = folds[folds.model == 'TERF'].sort_values('fold')[metric].to_numpy()
            o = folds[folds.model == other].sort_values('fold')[metric].to_numpy()
            d = a - o
            w_p = stats.wilcoxon(a, o).pvalue if np.any(d != 0) else 1.0
            t, t_p = corrected_ttest(d, n_train, n_test)
            sig_rows.append({
                'comparison': f'TERF vs {other}', 'metric': metric,
                'mean_diff': round(d.mean(), 4), 'std_diff': round(d.std(ddof=1), 4),
                'terf_better_folds': int((d > 0).sum()) if metric != 'normal_fpr' else int((d < 0).sum()),
                'ties': int((d == 0).sum()), 'folds': len(d),
                'wilcoxon_p': w_p, 'corrected_t': round(t, 3) if t == t else t, 'corrected_t_p': t_p,
            })
    sig = pd.DataFrame(sig_rows)

    folds.round(4).to_csv(os.path.join(res_dir, 'robustness_fold_metrics.csv'), index=False)
    summary.to_csv(os.path.join(res_dir, 'robustness_summary.csv'))
    sig.to_csv(os.path.join(res_dir, 'robustness_significance.csv'), index=False)

    fmt = lambda p: f"{p:.2e}" if p < 1e-3 else f"{p:.4f}"
    lines = [
        "=" * 72,
        "TERF ROBUSTNESS & SIGNIFICANCE REPORT",
        f"Dataset: results/wsn_attack_simulation.csv ({len(df):,} rows, synthetic) | {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "=" * 72,
        "",
        "1. SEED-42 SPLIT (same split as pipeline/02, 16,000 test rows)",
        f"   Std RF : acc {split42['Std RF']['accuracy']:.2f}  macro-F1 {split42['Std RF']['macro_f1']:.2f}  Grayhole recall {split42['Std RF']['grayhole_recall']:.2f}",
        f"   TERF   : acc {split42['TERF']['accuracy']:.2f}  macro-F1 {split42['TERF']['macro_f1']:.2f}  Grayhole recall {split42['TERF']['grayhole_recall']:.2f}",
        f"   McNemar (exact): rows only Std RF got right = {b}, rows only TERF got right = {c}, p = {fmt(mcnemar_p)}",
        "",
        f"2. REPEATED STRATIFIED {N_SPLITS}-FOLD CV x {N_REPEATS} REPEATS ({N_SPLITS * N_REPEATS} paired folds), mean (std) %",
        summary.to_string(),
        "",
        "3. PAIRED SIGNIFICANCE (TERF minus comparator; for normal_fpr lower is better)",
        sig.assign(wilcoxon_p=sig.wilcoxon_p.map(fmt), corrected_t_p=sig.corrected_t_p.map(fmt)).to_string(index=False),
        "",
        "NOTES",
        "  - Corrected t-test = Nadeau & Bengio (2003); it accounts for overlapping training sets",
        "    and is the more conservative of the two tests.",
        "  - All data is synthetic (pipeline/01); results say nothing about real WSN traffic.",
        "=" * 72,
    ]
    with open(os.path.join(res_dir, 'robustness_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("[3/3] " + "\n".join(lines))


if __name__ == '__main__':
    main()

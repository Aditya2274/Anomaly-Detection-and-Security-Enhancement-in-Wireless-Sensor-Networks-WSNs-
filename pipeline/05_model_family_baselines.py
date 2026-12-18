"""Do trust features help across model families?

For each classifier family we compare three feature sets on identical CV folds:
  Raw      : 15 raw network features
  +Ratio   : Raw + DATA_D / DATA_R
  +Trust   : Raw + 4 trust scores (TERF features)

Families: Logistic Regression, Decision Tree, Random Forest (TERF settings),
HistGradientBoosting, and an MLP. All live in scikit-learn (no extra installs);
every model is wrapped in a StandardScaler pipeline fitted on the training fold.

CV: repeated stratified 5-fold x 2 repeats (10 folds; the MLP makes 50 folds
too slow). Paired significance: Nadeau-Bengio corrected resampled t-test.

Split (--split):
  row  : repeated stratified 5-fold on rows (default; the protocol of published WSN-DS work)
  node : repeated stratified GROUP 5-fold on the sensor node, so no node is in both train and
         test. WSN-DS: node = id % 1000 (id = phase*1000 + node 0-99); synthetic: Node_ID.

Usage:  python3 pipeline/05_model_family_baselines.py [--dataset synthetic] [--split row]
Writes NEW files only: results/model_family_<dataset>[_node]_{folds,summary,significance}.csv
                       results/model_family_<dataset>[_node]_report.txt
"""

import argparse
import os
import time
import warnings

import numpy as np
import pandas as pd
from scipy import stats
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import RepeatedStratifiedKFold, StratifiedGroupKFold
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier

RES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results'))
EPS = 1e-4


def load_synthetic():
    """results/wsn_attack_simulation.csv (pipeline/01). Returns df, label column, feature sets."""
    df = pd.read_csv(os.path.join(RES_DIR, 'wsn_attack_simulation.csv'))
    df['Drop_Ratio'] = df['DATA_D'] / (df['DATA_R'] + EPS)
    raw = ['Is_CH', 'who_CH', 'Dist_To_CH', 'Rank', 'ADV_S', 'ADV_R', 'JOIN_S', 'JOIN_R',
           'SCH_S', 'SCH_R', 'DATA_S', 'DATA_R', 'DATA_F', 'DATA_D', 'Energy']
    trust = ['Direct_Trust', 'Energy_Trust', 'Control_Trust', 'Composite_Trust']
    return df, 'Attack_Type', {'Raw': raw, '+Ratio': raw + ['Drop_Ratio'], '+Trust': raw + trust}


WSNDS_PATH = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'data', 'WSN-DS.csv'))


def load_wsnds(ch_only=False):
    """Official WSN-DS (Almomani et al. 2016), data/WSN-DS.csv.

    Mapping (agreed before running):
      - drop exact duplicate rows (8,873) so no row is in both train and test
      - Raw   : the 16 behaviour columns; identifiers `id` and `who CH` excluded
      - +Ratio: Raw + Fwd_Ratio = Data_Sent_To_BS / (DATA_R + 1)
      - +Trust: Raw + Fwd_Ratio + Control_Trust (same formula as pipeline/01)
                + Energy_Trust = 1 - consumed energy / 5 J (fixed scale, no fold leakage)
      Composite trust is omitted: its weights assume [0,1] scores, which Fwd_Ratio is not.
    ch_only=True keeps cluster-head rows only (nearly all attacks are cluster heads,
    so this removes the Is_CH shortcut).
    """
    df = pd.read_csv(WSNDS_PATH)
    df.columns = [c.strip() for c in df.columns]
    df = df.drop_duplicates().reset_index(drop=True)
    if ch_only:
        df = df[df['Is_CH'] == 1].reset_index(drop=True)
    df['Fwd_Ratio'] = df['Data_Sent_To_BS'] / (df['DATA_R'] + 1.0)
    control = df['ADV_S'] + df['JOIN_S'] + df['SCH_S']
    total = df['DATA_S'] + df['DATA_R'] + control + EPS
    df['Control_Trust'] = np.clip(1.0 - (control / total) * 1.6, 0.0, 1.0)
    df['Energy_Trust'] = np.clip(1.0 - df['Expaned Energy'] / 5.0, 0.0, 1.0)
    raw = ['Time', 'Is_CH', 'Dist_To_CH', 'ADV_S', 'ADV_R', 'JOIN_S', 'JOIN_R', 'SCH_S', 'SCH_R',
           'Rank', 'DATA_S', 'DATA_R', 'Data_Sent_To_BS', 'dist_CH_To_BS', 'send_code', 'Expaned Energy']
    trust = ['Fwd_Ratio', 'Control_Trust', 'Energy_Trust']
    return df, 'Attack type', {'Raw': raw, '+Ratio': raw + ['Fwd_Ratio'], '+Trust': raw + trust}


DATASETS = {
    'synthetic': load_synthetic,
    'wsnds_full': lambda: load_wsnds(ch_only=False),
    'wsnds_ch': lambda: load_wsnds(ch_only=True),
}

FAMILIES = {
    'Logistic Regression': lambda s: LogisticRegression(max_iter=2000),
    'Decision Tree': lambda s: DecisionTreeClassifier(max_depth=12, random_state=s),
    'Random Forest': lambda s: RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=-1, random_state=s),
    'HistGradientBoosting': lambda s: HistGradientBoostingClassifier(random_state=s),
    'MLP': lambda s: MLPClassifier(hidden_layer_sizes=(64, 32), early_stopping=True, max_iter=200, random_state=s),
}


def corrected_ttest(d, n_train, n_test):
    d = np.asarray(d, float)
    var = d.var(ddof=1)
    if var == 0:
        return float('nan'), float('nan')
    t = d.mean() / np.sqrt((1 / len(d) + n_test / n_train) * var)
    return t, 2 * stats.t.sf(abs(t), df=len(d) - 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dataset', default='synthetic', choices=list(DATASETS))
    ap.add_argument('--repeats', type=int, default=2)
    ap.add_argument('--split', default='row', choices=['row', 'node'])
    args = ap.parse_args()
    warnings.filterwarnings('ignore', category=UserWarning)

    df, label, fsets = DATASETS[args.dataset]()
    y = df[label].astype(str).to_numpy()
    classes = sorted(set(y))
    gray = next((c for c in classes if c.lower().startswith('gray')), None)
    normal = next(c for c in classes if c.lower().startswith('normal'))
    print(f"[1/3] {args.dataset}: {len(df):,} rows, classes {classes}")
    # Train on integer codes: scikit-learn 1.7.2's MLPClassifier(early_stopping=True) crashes on
    # string labels (isnan on the predicted labels). Codes follow the sorted class names, so other
    # models are unaffected; predictions are mapped back to names before scoring.
    class_arr = np.array(classes)
    y_code = np.searchsorted(class_arr, y)

    if args.split == 'row':
        cv = RepeatedStratifiedKFold(n_splits=5, n_repeats=args.repeats, random_state=2026)
        splits = list(cv.split(df, y))
    else:
        groups = (df['id'] % 1000) if 'id' in df.columns else df['Node_ID']
        splits = [s for r in range(args.repeats)
                  for s in StratifiedGroupKFold(n_splits=5, shuffle=True, random_state=2026 + r).split(df, y, groups)]
        for tr, te in splits:
            assert not set(groups.iloc[tr]) & set(groups.iloc[te]), 'node in both train and test'
        print(f"      node split: {groups.nunique()} nodes, ~{groups.nunique() // 5} held out per fold")
    rows, t0 = [], time.time()
    for fold, (tr, te) in enumerate(splits):
        for fam, make in FAMILIES.items():
            for fs, cols in fsets.items():
                model = make_pipeline(StandardScaler(), make(fold))
                t1 = time.time()
                model.fit(df.iloc[tr][cols], y_code[tr])
                fit_s = time.time() - t1
                t1 = time.time()
                p = class_arr[model.predict(df.iloc[te][cols])]
                pred_ms = (time.time() - t1) * 1000 / len(te)
                yt = y[te]
                rows.append({
                    'fold': fold, 'family': fam, 'features': fs,
                    'accuracy': accuracy_score(yt, p) * 100,
                    'macro_f1': f1_score(yt, p, average='macro') * 100,
                    'grayhole_recall': recall_score(yt == gray, p == gray) * 100 if gray else np.nan,
                    'normal_fpr': ((p != normal) & (yt == normal)).sum() / (yt == normal).sum() * 100,
                    'fit_s': fit_s, 'predict_ms_per_row': pred_ms,
                })
        print(f"      fold {fold + 1}/{len(splits)} done ({time.time() - t0:.0f}s)")
    folds = pd.DataFrame(rows)

    metrics = ['accuracy', 'macro_f1', 'grayhole_recall', 'normal_fpr']
    summary = folds.groupby(['family', 'features'])[metrics + ['fit_s', 'predict_ms_per_row']].agg(['mean', 'std'])
    summary = summary.reindex([(f, s) for f in FAMILIES for s in fsets]).round(4)

    n_test = len(df) // 5
    sig = []
    for fam in FAMILIES:
        for a, b_ in (('+Trust', 'Raw'), ('+Ratio', 'Raw'), ('+Trust', '+Ratio')):
            for m in metrics:
                xa = folds[(folds.family == fam) & (folds.features == a)].sort_values('fold')[m].to_numpy()
                xb = folds[(folds.family == fam) & (folds.features == b_)].sort_values('fold')[m].to_numpy()
                t, p = corrected_ttest(xa - xb, len(df) - n_test, n_test)
                sig.append({'family': fam, 'comparison': f'{a} vs {b_}', 'metric': m,
                            'mean_diff': round(float(np.mean(xa - xb)), 4), 'corrected_t_p': p})
    sig = pd.DataFrame(sig)

    tag = f'model_family_{args.dataset}' + ('_node' if args.split == 'node' else '')
    folds.round(5).to_csv(os.path.join(RES_DIR, f'{tag}_folds.csv'), index=False)
    summary.to_csv(os.path.join(RES_DIR, f'{tag}_summary.csv'))
    sig.to_csv(os.path.join(RES_DIR, f'{tag}_significance.csv'), index=False)

    def table(metric):
        t = folds.groupby(['family', 'features'])[metric].mean().unstack()[list(fsets)].reindex(list(FAMILIES))
        return t.round(3).to_string()

    fmt = lambda p: 'n/a' if p != p else (f'{p:.1e}' if p < 1e-3 else f'{p:.3f}')
    gh = sig[sig.metric == 'grayhole_recall'].pivot(index='family', columns='comparison', values='corrected_t_p').reindex(list(FAMILIES))
    gh_d = sig[sig.metric == 'grayhole_recall'].pivot(index='family', columns='comparison', values='mean_diff').reindex(list(FAMILIES))
    gh_txt = pd.DataFrame({c: [f"{gh_d.loc[f, c]:+.2f} (p={fmt(gh.loc[f, c])})" for f in FAMILIES] for c in gh.columns}, index=list(FAMILIES))
    lines = [
        "=" * 78, f"DO TRUST FEATURES HELP ACROSS MODEL FAMILIES?  dataset = {args.dataset}",
        f"{len(df):,} rows | {'repeated stratified' if args.split == 'row' else 'node-grouped stratified'} 5-fold x {args.repeats} | {time.strftime('%Y-%m-%d %H:%M:%S')}", "=" * 78, "",
        "MACRO F1 (%)", table('macro_f1'), "", "GRAYHOLE RECALL (%)", table('grayhole_recall'), "",
        "NORMAL FALSE-POSITIVE RATE (%)", table('normal_fpr'), "", "FIT TIME (s)", table('fit_s'), "",
        "GRAYHOLE RECALL: mean difference in pp (corrected t-test p)", gh_txt.to_string(), "",
        "Full per-metric tests: " + f"results/{tag}_significance.csv", "=" * 78,
    ]
    with open(os.path.join(RES_DIR, f'{tag}_report.txt'), 'w') as f:
        f.write("\n".join(lines))
    print("[3/3] " + "\n".join(lines))


if __name__ == '__main__':
    main()

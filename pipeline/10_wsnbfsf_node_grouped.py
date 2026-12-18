"""How much of WSN-BFSF's reported accuracy survives when no node is in both train and test?

WSN-BFSF (Dener, Okur et al., IEEE IoT Journal 11(2), 2024, doi:10.1109/JIOT.2023.3292209;
Kaggle: celilokur/wsnbfsfdataset) is a 2023 NS-2 WSN dataset: 312,106 packet-event rows
from 200 nodes, classes normal / Blackhole / Flooding / Forwarding (selective forwarding).

What we found when profiling it (before writing this script):
  - Blackhole and Forwarding labels mark EVERY row emitted by 8 resp. 5 attacker nodes
    (their routine sends/receives too); Flooding marks rows whose Src_Node_ID is 18.
    A lookup "Node_id in attacker list, else Src_Node_ID == 18" scores 99.16% accuracy.
  - Event takes only the values 1, 2, 4 (apparently send / receive / forward); there are no
    drop events and data packets (106 B) are never logged as received, so a per-node
    drop/forward ratio (TERF's key feature) cannot be computed on this dataset.

Design (fixed before running):
  Feature sets
    ID-only    : Node_id, Src_Node_ID                       (pure identity lookup)
    All        : all 17 columns                             (what published work uses)
    No-ID      : All minus identity columns S_Node, Node_id, Src_Node_ID, Dest_Node_Num,
                 Source_IP_Port, Des_IP_Port (IP field "79.255" = node 79, port 255)
    Behaviour  : No-ID minus Time, Broadcast_ID, Src_Seq_Num, Dest_Seq_Num
                 (time stamps and per-originator counters)
  Splits
    row   : repeated stratified 5-fold on rows (the protocol of published WSN-BFSF results)
    node  : 5-fold grouped by Node_id; attacker nodes (Blackhole / Forwarding / node 18)
            are dealt round-robin over folds so every test fold holds unseen attackers,
            remaining nodes are shuffled round-robin. No node is in both train and test.
  Models  : Random Forest (TERF settings: 60 trees, depth 14), HistGradientBoosting.
  Metrics : accuracy, macro F1, per-class recall, Normal FPR (normal rows flagged as attack).

Usage:  python3 pipeline/10_wsnbfsf_node_grouped.py [--repeats 1]
Reads   data/WSN-BFSF.csv (download from Kaggle; not committed)
Writes NEW files only: results/wsnbfsf_node_grouped_{folds,summary}.csv
                       results/wsnbfsf_node_grouped_report.txt
"""

import argparse
import os
import time
import warnings

import numpy as np
import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.metrics import accuracy_score, f1_score, recall_score
from sklearn.model_selection import StratifiedKFold

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..'))
DATA_PATH = os.path.join(ROOT, 'data', 'WSN-BFSF.csv')
RES_DIR = os.path.join(ROOT, 'results')
TAG = 'wsnbfsf_node_grouped'
N_FOLDS = 5
FLOODER = 18

ALL = ['Event', 'Time', 'S_Node', 'Node_id', 'Rest_Energy', 'Trace_Level', 'Mac_Type_Pckt',
       'Source_IP_Port', 'Des_IP_Port', 'Packet_Size', 'TTL', 'Hop_Count', 'Broadcast_ID',
       'Dest_Node_Num', 'Dest_Seq_Num', 'Src_Node_ID', 'Src_Seq_Num']
ID_COLS = ['S_Node', 'Node_id', 'Src_Node_ID', 'Dest_Node_Num', 'Source_IP_Port', 'Des_IP_Port']
NO_ID = [c for c in ALL if c not in ID_COLS]
BEHAVIOUR = [c for c in NO_ID if c not in ('Time', 'Broadcast_ID', 'Src_Seq_Num', 'Dest_Seq_Num')]
FSETS = {'ID-only': ['Node_id', 'Src_Node_ID'], 'All': ALL, 'No-ID': NO_ID, 'Behaviour': BEHAVIOUR}

MODELS = {
    'Random Forest': lambda s: RandomForestClassifier(n_estimators=60, max_depth=14, n_jobs=-1, random_state=s),
    'HistGradientBoosting': lambda s: HistGradientBoostingClassifier(random_state=s),
}


def lookup_accuracy(df):
    """The no-ML lookup rule from the profiling step, on all rows."""
    bh = set(df.loc[df.Class == 'Blackhole', 'Node_id'])
    sf = set(df.loc[df.Class == 'Forwarding', 'Node_id'])
    pred = np.where(df.Node_id.isin(bh), 'Blackhole',
                    np.where(df.Node_id.isin(sf), 'Forwarding',
                             np.where(df.Src_Node_ID == FLOODER, 'Flooding', 'normal')))
    return (pred == df.Class.to_numpy()).mean(), sorted(bh), sorted(sf)


def node_folds(df, bh, sf, seed):
    """Yield (train_idx, test_idx) with every node's rows in exactly one test fold."""
    rng = np.random.default_rng(seed)
    nodes = np.array(sorted(df.Node_id.unique()))
    attackers = [n for n in list(rng.permutation(bh)) + list(rng.permutation(sf)) + [FLOODER]]
    others = [n for n in rng.permutation(nodes) if n not in set(attackers)]
    fold_of = {}
    for i, n in enumerate(attackers + others):   # round-robin: attackers spread first
        fold_of[n] = i % N_FOLDS
    f = df.Node_id.map(fold_of).to_numpy()
    for k in range(N_FOLDS):
        yield np.where(f != k)[0], np.where(f == k)[0]


def scores(y_true, y_pred, classes):
    rec = recall_score(y_true, y_pred, labels=classes, average=None, zero_division=0)
    normal = y_true == 'normal'
    out = {'accuracy': accuracy_score(y_true, y_pred),
           'macro_f1': f1_score(y_true, y_pred, labels=classes, average='macro', zero_division=0),
           'normal_fpr': float((y_pred[normal] != 'normal').mean())}
    for c, r in zip(classes, rec):
        out[f'recall_{c}'] = r
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--repeats', type=int, default=1)
    args = ap.parse_args()
    warnings.filterwarnings('ignore', category=UserWarning)

    if not os.path.exists(DATA_PATH):
        raise SystemExit(f'Missing {DATA_PATH}: download WSN-BFSF from Kaggle (celilokur/wsnbfsfdataset).')
    df = pd.read_csv(DATA_PATH)
    y = df['Class'].astype(str).to_numpy()
    classes = sorted(set(y))
    lk_acc, bh, sf = lookup_accuracy(df)
    print(f'[1/3] {len(df):,} rows, {df.Node_id.nunique()} nodes, classes {classes}')
    print(f'      lookup rule accuracy {lk_acc:.4f}; Blackhole nodes {bh}; Forwarding nodes {sf}')

    rows = []
    t0 = time.time()
    for rep in range(args.repeats):
        seed = 42 + rep
        splits = {
            'row': list(StratifiedKFold(N_FOLDS, shuffle=True, random_state=seed).split(df, y)),
            'node': list(node_folds(df, bh, sf, seed)),
        }
        for split, folds in splits.items():
            for k, (tr, te) in enumerate(folds):
                for fs, cols in FSETS.items():
                    X = df[cols].to_numpy()
                    for mname, make in MODELS.items():
                        m = make(seed).fit(X[tr], y[tr])
                        r = scores(y[te], m.predict(X[te]), classes)
                        r.update(split=split, repeat=rep, fold=k, features=fs, model=mname,
                                 test_rows=len(te), test_nodes=df.Node_id.iloc[te].nunique())
                        rows.append(r)
                print(f'[2/3] rep {rep} {split:4s} fold {k + 1}/{N_FOLDS} done ({time.time() - t0:.0f}s)')

    folds = pd.DataFrame(rows)
    metrics = ['accuracy', 'macro_f1', 'normal_fpr'] + [f'recall_{c}' for c in classes]
    folds[['split', 'repeat', 'fold', 'features', 'model', 'test_rows', 'test_nodes'] + metrics] \
        .round(5).to_csv(os.path.join(RES_DIR, f'{TAG}_folds.csv'), index=False)
    summary = folds.groupby(['model', 'features', 'split'])[metrics].agg(['mean', 'std'])
    summary.round(5).to_csv(os.path.join(RES_DIR, f'{TAG}_summary.csv'))

    def pct(m, f, s, metric):
        sub = folds[(folds.model == m) & (folds.features == f) & (folds.split == s)][metric] * 100
        return f'{sub.mean():6.2f} ± {sub.std():5.2f}'

    lines = ['WSN-BFSF: row-stratified vs node-grouped cross-validation (pipeline/10)',
             '=' * 72,
             f'Data: {len(df):,} rows, {df.Node_id.nunique()} nodes, classes {classes}',
             f'Folds: {N_FOLDS} x {args.repeats} repeat(s) per split; seeds 42..{41 + args.repeats}',
             f'No-ML lookup (Node_id in attacker list, else Src_Node_ID == {FLOODER}): '
             f'{lk_acc * 100:.2f}% accuracy',
             f'Blackhole nodes {bh}; Forwarding nodes {sf}; flooder node {FLOODER}',
             'Values: mean ± sd over folds, in %.', '']
    for metric in metrics:
        lines.append(f'--- {metric} ---')
        lines.append(f'{"model":22s} {"features":10s} {"row split":>16s} {"node split":>16s}')
        for m in MODELS:
            for f in FSETS:
                lines.append(f'{m:22s} {f:10s} {pct(m, f, "row", metric):>16s} {pct(m, f, "node", metric):>16s}')
        lines.append('')
    lines += ['Reading guide:',
              '  row split  = same nodes in train and test (protocol of published WSN-BFSF results).',
              '  node split = test nodes never seen in training; attacker labels must be inferred',
              '               from behaviour, not identity.',
              '  The gap between the two, and between ID-only and Behaviour, measures how much of',
              '  the row-split accuracy comes from recognising node identities.']
    report = '\n'.join(lines)
    with open(os.path.join(RES_DIR, f'{TAG}_report.txt'), 'w') as fh:
        fh.write(report + '\n')
    print('[3/3] wrote results/' + TAG + '_{folds,summary}.csv and _report.txt')
    print(report)


if __name__ == '__main__':
    main()

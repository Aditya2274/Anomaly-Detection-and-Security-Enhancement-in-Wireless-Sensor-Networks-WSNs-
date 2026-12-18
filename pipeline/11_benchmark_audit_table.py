"""Paper-ready benchmark-audit table: row split vs node split, mean ± sd over folds.

Builds one table from the fold files that pipeline/05 and pipeline/10 already wrote
(no model is retrained):
  results/model_family_wsnds_{full,ch}_folds.csv        row split (pipeline/05 --split row)
  results/model_family_wsnds_{full,ch}_node_folds.csv   node split (pipeline/05 --split node)
  results/wsnbfsf_node_grouped_folds.csv               WSN-BFSF, both splits (pipeline/10)

Usage:  python3 pipeline/11_benchmark_audit_table.py [--model "Random Forest"]
Writes: results/benchmark_audit_table.csv   (every model / feature set, long format)
        results/benchmark_audit_table.md    (the chosen model, formatted for the paper)
All values are percentages; sd is the fold-to-fold standard deviation (n = number of folds).
"""

import argparse
import os

import pandas as pd

RES_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results'))
METRICS = ['accuracy', 'macro_f1', 'normal_fpr', 'recall_attack_1', 'recall_attack_2']


def wsnds_rows():
    """WSN-DS: attack recall columns are Grayhole only (the class TERF targets)."""
    out = []
    for subset, label in (('full', 'WSN-DS (all rows)'), ('ch', 'WSN-DS (cluster heads)')):
        for split, suffix in (('row', ''), ('node', '_node')):
            path = os.path.join(RES_DIR, f'model_family_wsnds_{subset}{suffix}_folds.csv')
            df = pd.read_csv(path).rename(columns={'family': 'model', 'grayhole_recall': 'recall_attack_1'})
            df['recall_attack_2'] = float('nan')
            df['dataset'], df['split'] = label, split
            out.append(df)
    return pd.concat(out, ignore_index=True)


def wsnbfsf_rows():
    """WSN-BFSF: fractions -> %, attack recalls are Blackhole and Forwarding."""
    df = pd.read_csv(os.path.join(RES_DIR, 'wsnbfsf_node_grouped_folds.csv'))
    for c in ['accuracy', 'macro_f1', 'normal_fpr', 'recall_Blackhole', 'recall_Forwarding']:
        df[c] = df[c] * 100
    df = df.rename(columns={'recall_Blackhole': 'recall_attack_1', 'recall_Forwarding': 'recall_attack_2'})
    df['dataset'] = 'WSN-BFSF'
    return df


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='Random Forest')
    args = ap.parse_args()

    df = pd.concat([wsnds_rows(), wsnbfsf_rows()], ignore_index=True)
    keys = ['dataset', 'model', 'features', 'split']
    agg = df.groupby(keys)[METRICS].agg(['mean', 'std'])
    agg.columns = [f'{m}_{s}' for m, s in agg.columns]
    agg['n_folds'] = df.groupby(keys).size()
    agg = agg.reset_index()
    agg.round(4).to_csv(os.path.join(RES_DIR, 'benchmark_audit_table.csv'), index=False)

    def cell(r, m):
        mu, sd = r[f'{m}_mean'], r[f'{m}_std']
        if pd.isna(mu):
            return '–'
        return f'{mu:.2f} ± {sd:.2f}'

    order = {'WSN-DS (all rows)': 0, 'WSN-DS (cluster heads)': 1, 'WSN-BFSF': 2}
    feat_order = {'Raw': 0, '+Ratio': 1, '+Trust': 2, 'ID-only': 3, 'All': 4, 'No-ID': 5, 'Behaviour': 6}
    sel = agg[agg.model == args.model].copy()
    sel = sel[(sel.dataset == 'WSN-BFSF') | (sel.features == 'Raw')]
    sel = sel.sort_values(['dataset', 'features', 'split'],
                          key=lambda s: s.map(order) if s.name == 'dataset'
                          else s.map(feat_order) if s.name == 'features'
                          else s.map({'row': 0, 'node': 1}))

    lines = [f'# Benchmark audit: row split vs node split ({args.model}; mean ± sd over folds, %)', '',
             'Attack recall 1 / 2: Grayhole / – for WSN-DS; Blackhole / Forwarding for WSN-BFSF.',
             'Row split: random stratified folds (the protocol of published work). '
             'Node split: no sensor node in both train and test.', '',
             '| Dataset | Features | Split | n | Accuracy | Macro F1 | Normal FPR | Attack recall 1 | Attack recall 2 |',
             '|---|---|---|---|---|---|---|---|---|']
    for _, r in sel.iterrows():
        lines.append(f"| {r.dataset} | {r.features} | {r.split} | {int(r.n_folds)} | "
                     + ' | '.join(cell(r, m) for m in METRICS) + ' |')
    lines += ['', 'Source: pipeline/05 (WSN-DS) and pipeline/10 (WSN-BFSF) fold files; built by pipeline/11.',
              'WSN-DS rows use the Raw feature set; WSN-DS row split (all rows) has 5 folds, every other cell 10.']
    md = '\n'.join(lines) + '\n'
    with open(os.path.join(RES_DIR, 'benchmark_audit_table.md'), 'w') as f:
        f.write(md)
    print(md)


if __name__ == '__main__':
    main()

# Benchmark audit: row split vs node split (Random Forest; mean ± sd over folds, %)

Attack recall 1 / 2: Grayhole / – for WSN-DS; Blackhole / Forwarding for WSN-BFSF.
Row split: random stratified folds (the protocol of published work). Node split: no sensor node in both train and test.

| Dataset | Features | Split | n | Accuracy | Macro F1 | Normal FPR | Attack recall 1 | Attack recall 2 |
|---|---|---|---|---|---|---|---|---|
| WSN-DS (all rows) | Raw | row | 5 | 99.61 ± 0.02 | 97.56 ± 0.13 | 0.15 ± 0.02 | 97.12 ± 0.31 | – |
| WSN-DS (all rows) | Raw | node | 10 | 99.60 ± 0.04 | 97.28 ± 0.61 | 0.15 ± 0.03 | 97.07 ± 0.25 | – |
| WSN-DS (cluster heads) | Raw | row | 10 | 97.91 ± 0.15 | 97.66 ± 0.15 | 4.90 ± 0.47 | 97.86 ± 0.34 | – |
| WSN-DS (cluster heads) | Raw | node | 10 | 97.85 ± 0.31 | 97.41 ± 0.60 | 5.00 ± 1.54 | 97.78 ± 0.42 | – |
| WSN-BFSF | ID-only | row | 10 | 99.68 ± 0.02 | 98.56 ± 0.08 | 0.33 ± 0.02 | 100.00 ± 0.00 | 100.00 ± 0.00 |
| WSN-BFSF | ID-only | node | 10 | 91.70 ± 3.09 | 64.88 ± 12.18 | 4.98 ± 3.36 | 25.02 ± 31.96 | 60.00 ± 51.64 |
| WSN-BFSF | All | row | 10 | 99.92 ± 0.02 | 99.62 ± 0.13 | 0.00 ± 0.00 | 98.81 ± 0.41 | 98.86 ± 0.61 |
| WSN-BFSF | All | node | 10 | 91.95 ± 3.06 | 65.01 ± 12.36 | 4.64 ± 3.20 | 25.00 ± 31.94 | 55.42 ± 48.10 |
| WSN-BFSF | No-ID | row | 10 | 94.03 ± 0.02 | 53.86 ± 0.25 | 0.06 ± 0.01 | 0.90 ± 0.11 | 11.12 ± 0.64 |
| WSN-BFSF | No-ID | node | 10 | 93.64 ± 1.49 | 50.31 ± 1.51 | 0.24 ± 0.27 | 0.40 ± 0.97 | 4.60 ± 5.18 |
| WSN-BFSF | Behaviour | row | 10 | 92.06 ± 0.08 | 50.46 ± 0.48 | 1.85 ± 0.05 | 2.87 ± 0.44 | 7.02 ± 0.79 |
| WSN-BFSF | Behaviour | node | 10 | 91.23 ± 1.28 | 46.75 ± 0.83 | 2.36 ± 0.30 | 0.93 ± 1.53 | 2.68 ± 2.62 |

Source: pipeline/05 (WSN-DS) and pipeline/10 (WSN-BFSF) fold files; built by pipeline/11.
WSN-DS rows use the Raw feature set; WSN-DS row split (all rows) has 5 folds, every other cell 10.

"""Run the trained TERF model over every row of the dataset for the frontend console.

Input : results/wsn_attack_simulation.csv, results/terf_model.joblib (pipeline/02)
Output: results/terf_predictions.csv       one line per dataset row, same order
        results/terf_predictions_meta.json  provenance + headline metrics

Each output row records whether the dataset row was in the model's TEST split
(held out during training) or its TRAIN split. Accuracy is only meaningful on
test rows: on training rows the model has already seen the answer.

Run: .venv/bin/python pipeline/08_predict_dataset.py
"""

import hashlib
import json
import os
import time

import joblib
import numpy as np
import pandas as pd
import sklearn

RES = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', 'results'))
DATA = os.path.join(RES, 'wsn_attack_simulation.csv')
MODEL = os.path.join(RES, 'terf_model.joblib')
OUT_CSV = os.path.join(RES, 'terf_predictions.csv')
OUT_META = os.path.join(RES, 'terf_predictions_meta.json')


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def main():
    df = pd.read_csv(DATA)
    bundle = joblib.load(MODEL)
    for key in ('test_index', 'sklearn_version', 'dataset_rows'):
        if key not in bundle:
            raise SystemExit(f'{MODEL} has no "{key}". Retrain with pipeline/02_train_and_evaluate_terf.py.')
    if bundle['sklearn_version'] != sklearn.__version__:
        raise SystemExit(f"Model saved with scikit-learn {bundle['sklearn_version']}, running {sklearn.__version__}. "
                         'Retrain with pipeline/02 or install the matching version.')
    if bundle['dataset_rows'] != len(df):
        raise SystemExit(f"Model was trained on {bundle['dataset_rows']} rows but the dataset has {len(df)}. Retrain.")

    classes = list(bundle['classes'])
    X = bundle['scaler'].transform(df[bundle['features']])
    t0 = time.perf_counter()
    proba = bundle['model'].predict_proba(X)
    secs = time.perf_counter() - t0

    # model.classes_ are label-encoded indices into the saved class names
    col_names = [classes[int(c)] for c in bundle['model'].classes_]
    best = proba.argmax(axis=1)
    predicted = np.array(col_names, dtype=object)[best]
    confidence = proba[np.arange(len(df)), best]

    split = np.full(len(df), 'train', dtype=object)
    split[bundle['test_index']] = 'test'
    truth = df['Attack_Type'].to_numpy()
    correct = (predicted == truth).astype(int)

    out = pd.DataFrame({
        'Row': np.arange(len(df)),
        'Node_ID': df['Node_ID'],
        'Time': df['Time'],
        'Split': split,
        'Predicted': predicted,
        'Confidence': np.round(confidence, 4),
        'Correct': correct,
    })
    out.to_csv(OUT_CSV, index=False)

    test = split == 'test'
    meta = {
        'generated': time.strftime('%Y-%m-%d %H:%M:%S'),
        'model_file': 'results/terf_model.joblib',
        'model_sha256': sha256(MODEL),
        'dataset_file': 'results/wsn_attack_simulation.csv',
        'dataset_sha256': sha256(DATA),
        'sklearn_version': sklearn.__version__,
        'rows': int(len(df)),
        'test_rows': int(test.sum()),
        'train_rows': int((~test).sum()),
        'classes': classes,
        'test_accuracy': round(float(correct[test].mean()), 6),
        'train_accuracy': round(float(correct[~test].mean()), 6),
        'inference_seconds_all_rows': round(secs, 3),
        'inference_ms_per_row': round(secs * 1000.0 / len(df), 5),
    }
    with open(OUT_META, 'w') as f:
        json.dump(meta, f, indent=2)

    print(f'Predicted {len(df):,} rows in {secs:.2f} s ({meta["inference_ms_per_row"]} ms/row)')
    print(f'Test accuracy  ({meta["test_rows"]:,} unseen rows): {meta["test_accuracy"] * 100:.2f}%')
    print(f'Train accuracy ({meta["train_rows"]:,} seen rows):   {meta["train_accuracy"] * 100:.2f}%')
    print(f'Wrote {OUT_CSV}\n      {OUT_META}')


if __name__ == '__main__':
    main()

# End-to-End Codebase Flow: From Cyberattack Generation to Live Dashboard

This document provides a detailed walkthrough of how data and logic flow across our entire codebase: starting from the mathematical simulation of WSN cyberattacks, through multi-model machine learning training and evaluation, up to real-time waveform rendering and automated quarantine on the interactive web dashboard.

---

## High-Level System Workflow Diagram

```mermaid
flowchart TD
    subgraph Stage1 ["STAGE 1: Traffic & Attack Generation (pipeline/01_simulate_wsn_traffic.py)"]
        A1["LEACH Protocol Topology Rules<br/>(100 Nodes, Clusters, TDMA slots)"] --> A2["Inject Attack Logic:<br/>Normal, Blackhole, Grayhole, Flooding, Scheduling"]
        A2 --> A3["Dynamic Trust Engineering:<br/>Direct, Energy, Control & Composite Trust"]
        A3 --> A4["Save Dataset: results/wsn_attack_simulation.csv<br/>(80,000 records)"]
    end

    subgraph Stage2 ["STAGE 2: Model Training & Benchmarking (pipeline/02_train_and_evaluate_terf.py)"]
        A4 --> B1["Stratified 80/20 Train/Test Split<br/>(64,000 Train / 16,000 Test)"]
        B1 --> B2["StandardScaler Normalization (Fit on Train only)"]
        B2 --> B3["Train 4 Candidate Models:<br/>Logistic Regression, Decision Tree, Standard RF, TERF"]
        B3 --> B4["Evaluate Metrics & Save Artifacts:<br/>• results/terf_model.joblib<br/>• results/cyberattack_report.txt<br/>• results/cyberattack_model_comparison.csv"]
    end

    subgraph Stage3 ["STAGE 3: Local Server Bridge (frontend/server.py)"]
        C1["Python http.server on port 8000"] --> C2["Serves frontend/index.html + dataset CSV"]
        B4 --> C3["Loads results/terf_model.joblib<br/>POST /api/predict · GET /api/predict-row"]
        B4 --> P8["pipeline/08_predict_dataset.py<br/>results/terf_predictions.csv (+ SHA-256 meta)"]
        P8 --> C4["GET /terf_predictions.csv<br/>only if model + dataset hashes match"]
    end

    subgraph Stage4 ["STAGE 4: Live Security Operations Dashboard (frontend/index.html)"]
        C3 --> D0["Manual Sandbox<br/>(live TERF inference)"]
        C2 --> D1["Scenario Buttons<br/>(All traffic, Normal, Blackhole, Grayhole, Flooding, Scheduling)"]
        D1 --> D2["Stream Engine (loop)<br/>Replays real dataset rows ~5/s, each classified by C3"]
        C3 --> D2
        D2 --> D3["HTML5 Canvas Waveforms:<br/>Forwarded, Dropped, Control, Composite Trust"]
        D2 --> D4["Trust Policy Layer:<br/>static composite-trust thresholds of the replayed row"]
        C4 --> D6["Model vs Ground Truth card + forensic columns<br/>(accuracy, confusion matrix, test/train split)"]
        B4 -.-> D5["Embedded Benchmark Table:<br/>Displays Trained Model Accuracy & F1 Scores"]
    end
```

---

# Stage 1: How the Cyberattacks Dataset Is Generated
**File:** `pipeline/01_simulate_wsn_traffic.py`

This script synthesizes **80,000 Wireless Sensor Network records** using WSN-DS-style column names and attack classes. Values are drawn from per-class NumPy distributions (seed 42); this is a synthetic generator, not an NS-2 reproduction of WSN-DS.

### 1. Defining Topology & Class Proportions (Lines 18–47)
The function `generate_wsn_attack_dataset()` sets up:
* **70% Normal** (56,000 rows)
* **8% Blackhole** (6,400 rows)
* **8% Grayhole** (6,400 rows)
* **8% Flooding** (6,400 rows)
* **6% Scheduling** (4,800 rows)

Each row represents an observation of a sensor node ($1$ to $100$) operating under the **LEACH (Low-Energy Adaptive Clustering Hierarchy)** routing protocol:
* `Node_ID`: Sensor identifier ($1$ to $100$).
* `Time`: Simulation timestamp in seconds.
* `Is_CH`: $1$ if Cluster Head, $0$ if regular member node.
* `who_CH`: Which Cluster Head the node reports to.
* `Dist_To_CH`: Euclidean distance to Cluster Head in meters.
* `Rank`: Routing level / tree depth.

### 2. Generating Specific Attack Behaviors (Lines 59–100)
The script iterates through each attack class and applies realistic protocol and physical channel rules:

* **Normal Traffic (Lines 59–65):**
  Uses a Beta distribution (`rng.beta(1.5, 20.0)`) to simulate natural wireless background noise: mean drop ≈ $7\\%$, most values $1\\%–18\\%$. The parameters are hand-set, not fitted to measured traces; `pipeline/09` tests other values. The node forwards almost everything it receives (`DATA_F = DATA_R - DATA_D`). Battery drains slowly ($0.04–0.18$ J).
* **Blackhole Attack (Lines 66–73):**
  Attracts high transit traffic (`DATA_R = 100–400`) and drops $92\\%–100\\%$ of all packets. `DATA_F` is forced to zero.
* **Grayhole Attack (Lines 74–80):**
  Stealth selective dropping: drops $28\\%–62\\%$ of packets to mimic high channel collision and evade naive threshold detectors.
* **Flooding Attack (Lines 81–91):**
  Broadcast storm: Advertisement packets (`ADV_S: 45–200`) and Join packets (`JOIN_S: 30–150`) spike. Overwhelms neighbor queues and drains battery rapidly ($0.40–0.85$ J).
* **Scheduling Attack (Lines 92–100):**
  Transmits outside assigned TDMA slots, creating channel contention and collision drops ($16\\%–38\\%$).

### 3. Engineering the 4 Dynamic Trust Scores (Lines 126–154)
Before saving the dataset, the script computes the four trust metrics used as extra features:
```python
# 1. Direct Trust: ratio of forwarded packets to received packets
df['Direct_Trust'] = np.clip(df['DATA_F'] / (df['DATA_R'] + 1e-4), 0.0, 1.0)

# 2. Energy Trust: ratio of residual energy to initial battery capacity (2.0J)
df['Energy_Trust'] = np.clip(df['Energy'] / 2.0, 0.0, 1.0)

# 3. Control Trust: penalizes broadcast storms exceeding expected quotas
control_ratio = (df['ADV_S'] + df['JOIN_S'] + df['SCH_S']) / (total_packets + 1e-4)
df['Control_Trust'] = np.clip(1.0 - (control_ratio * 1.6), 0.0, 1.0)

# 4. Composite Trust: multi-factor weighted fusion
df['Composite_Trust'] = 0.50 * df['Direct_Trust'] + 0.30 * df['Control_Trust'] + 0.20 * df['Energy_Trust']
```

The 80,000 rows are shuffled and saved as `results/wsn_attack_simulation.csv`.

---

# Stage 2: How the ML Models Are Trained & Evaluated
**File:** `pipeline/02_train_and_evaluate_terf.py`

### 1. Ingestion & Feature Partitioning (Lines 28–54)
The script loads the CSV and defines two distinct feature sets:
* **`raw_network_features` (15 features):** `Is_CH`, `who_CH`, `Dist_To_CH`, `Rank`, `ADV_S`, `ADV_R`, `JOIN_S`, `JOIN_R`, `SCH_S`, `SCH_R`, `DATA_S`, `DATA_R`, `DATA_F`, `DATA_D`, `Energy`.
* **`terf_features` (19 features):** The 15 raw features **+** the 4 calculated trust scores (`Direct_Trust`, `Energy_Trust`, `Control_Trust`, `Composite_Trust`).

### 2. Fair Stratified Train/Test Split (Lines 61–71)
* Splitting is done using `train_test_split(test_size=0.20, stratify=y_multiclass, random_state=42)`.
* This yields **64,000 training records** and **16,000 held-out test records**.
* Stratification guarantees that both the train and test sets have identical class proportions across Blackhole, Grayhole, Flooding, Scheduling, and Normal traffic.

### 3. Feature Normalization (Lines 72–80)
`StandardScaler` is fitted **strictly on the training split** and applied to the test split, preventing data leakage.

### 4. Training the 4 Candidate Models (Lines 85–136)
The script trains:
1. **Logistic Regression** (baseline linear classifier)
2. **Decision Tree** (interpretable tree baseline)
3. **Standard Random Forest** (60 trees, trained **only on raw network features**)
4. **Trust-Enhanced Random Forest - TERF** (60 trees, trained on **raw features + trust features**)

### 5. Computing Metrics & Exporting Artifacts (Lines 138–223)
* Accuracy, Macro Precision, Macro Recall, Macro F1, False Positive Rate (FPR), and inference latency are computed.
* The script saves:
  * `results/terf_model.joblib`: The serialized trained model + scaler.
  * `results/cyberattack_report.txt`: Complete human-readable summary.
  * `results/cyberattack_model_comparison.csv`: Table of cross-model performance.
  * `results/cyberattack_per_class_metrics.csv`: Per-attack class breakdown.

---

# Stage 3: The Server Bridge
**File:** `frontend/server.py`

A lightweight local HTTP server built on Python's standard library (`http.server`), plus an optional model endpoint:
* `GET /`, `/index.html` serves the dashboard; `GET /wsn_attack_simulation.csv` serves the 80,000-row dataset.
* At startup, `load_model()` loads `results/terf_model.joblib` (model, scaler, feature list, classes) and computes the median of Normal rows for the features the sandbox does not expose (`Is_CH`, `who_CH`, `Dist_To_CH`, `Rank`, `ADV_R`, `JOIN_R`, `DATA_S`). This needs numpy, pandas, scikit-learn and joblib, so start it with the project `.venv`.
* `GET /api/model-info` reports whether the model loaded, its features, and the held-constant values.
* `POST /api/predict` takes JSON `{DATA_R, DATA_F, ADV_S, JOIN_S, SCH_S, SCH_R, Energy}` and validates it (numbers only, bounded ranges, `DATA_F ≤ DATA_R`, body ≤ 4 KB). It builds the 19 features with the same formulas as `pipeline/01` and returns the TERF class, all class probabilities, the trust scores and the inference time.
* If the model cannot load, `/api/predict` returns HTTP 503 and the dashboard falls back to a labelled rule-based estimate.
* `GET /api/predict-row?row=N` runs TERF on dataset row `N` using all 19 of its real features and returns the prediction, probabilities, ground truth, train/test split, the row's fields and the latency (feeds the live stream).
* `GET /api/predictions-meta` and `GET /terf_predictions.csv` serve the per-row predictions from `pipeline/08_predict_dataset.py`, but only while the SHA-256 of the model and dataset match the ones recorded when the predictions were made (HTTP 409 otherwise).

---

# Stage 4: How Results Are Rendered on the Dashboard
**File:** `frontend/index.html`

### 1. Data-backed panels (from the real CSV)
`loadDataset()` fetches `/wsn_attack_simulation.csv` and parses it in the browser with a strict parser (required columns checked; malformed rows skipped and counted, never filled with defaults). There is no synthetic fallback: if the file cannot be loaded (e.g. the page is opened as `file://`), a blocking "Dataset not loaded" notice is shown. `loadPredictions()` then attaches the TERF prediction for every row from `/terf_predictions.csv`, after the server has verified it matches the current model and dataset. Cluster health, attack and security-state distributions, the observation-window filter, the forensic table and all exports are computed from these rows. The `Security_State` shown is the static policy stored in the CSV (`Composite_Trust` ≥ 0.75 NORMAL, ≥ 0.55 SUSPICIOUS, ≥ 0.40 VERIFICATION, else ISOLATION_CANDIDATE).

### 2. Manual attack sandbox (live model inference)
* Seven sliders: `DATA_R`, `DATA_F`, `ADV_S`, `JOIN_S`, `SCH_S`, `SCH_R`, `Energy`. `DATA_D` is derived.
* Each change is debounced (120 ms) and sent to `POST /api/predict`; only the newest response is rendered.
* The verdict shows the model's predicted class and its probability, all class probabilities, and the inference time. A footer names the model file and the features held at typical values.
* Presets (`MANUAL_PRESETS`) are the median row of each class in `results/wsn_attack_simulation.csv`, and each is classified correctly by the model.
* The policy pill uses the same static composite-trust thresholds as above.
* If the endpoint is unavailable, `renderRuleVerdict()` shows a hand-written threshold rule, clearly labelled "Rule-based estimate".

### 3. Live packet stream (real rows, live inference)
`loop()` takes the next real row (time order, within the observation window) of the chosen scenario: *All traffic* or one ground-truth class. It calls `GET /api/predict-row?row=N`, which runs TERF on that row's 19 real features, and schedules the next tick 200 ms after the answer arrives (about 5 rows per second). The panel shows the verdict and confidence, the ground truth with ✓/✗, the train/test split, server inference time, and a cross-check against `results/terf_predictions.csv`. The policy action uses the row's composite trust with the same thresholds (0.40 / 0.55 / 0.75). If the request fails the stream stops and shows the reason; nothing is generated. "Inject profile into live stream" shows the sandbox's current inputs and verdict, labelled as a sandbox profile.

### 4. Waveform rendering
`drawRetinaCanvas(i)` redraws four canvases: forwarded packets (`DATA_F`), dropped packets (`DATA_D`), control broadcasts, and composite trust.

### 5. Benchmark table
`renderBenchmarkTable()` displays the values from `results/cyberattack_model_comparison.csv` (hard-coded in the page): Standard RF accuracy 99.49%, TERF accuracy 99.62%, TERF Normal FPR 0.47%. Per-class Grayhole recall is 98.05% (Standard RF) vs 99.38% (TERF).

---

# Stage 5: Research Experiments (`pipeline/03`–`07`)
All scripts read existing data and write **new** files in `results/` only.

| Script | What it does | Key output |
|---|---|---|
| `03_robustness_eval.py` | 50 paired CV folds: Std RF vs RF + drop ratio vs TERF; McNemar and Nadeau–Bengio corrected t-tests | `robustness_report.txt` |
| `04_detectability_curve.py` | Trains on the standard split, then tests fresh Grayhole nodes with a fixed per-packet drop probability d = 2–60%. Includes the best possible single-window rule (99th-percentile threshold) | `detectability_report.txt` |
| `05_model_family_baselines.py --dataset {synthetic, wsnds_ch, wsnds_full}` | LR / DT / RF / HistGradientBoosting / MLP × Raw / +Ratio / +Trust on identical folds; WSN-DS loader (dedup, drop identifiers, forwarding ratio) | `model_family_*_report.txt` |
| `06_temporal_detectability.py` | Simulates honest and Grayhole nodes over 30 windows and compares TERF, the original AT-TERF, AT-TERF + deviation monitor, CUSUM, and mean/EWMA trust, all calibrated on separate honest nodes | `temporal_detectability_report.txt` |
| `07_at_terf_v2_stress.py` | On/off attackers and 7% interference windows (simulator v2, 600 nodes × 150 windows): original vs fixed AT-TERF vs CUSUM | `at_terf_v2_stress_report.txt` |
| `09_noise_sensitivity.py` | Reruns the single-window and temporal detectability experiments under seven honest-loss models (mean 3%, 7% ×3 spreads, 13%, 20%, 30%; range based on Zhao & Govindan 2003), retraining TERF and recalibrating the monitor and CUSUM each time | `noise_sensitivity_report.txt` |
| `cusum_baseline.py` | One-sided CUSUM on Direct Trust with an honest-calibrated threshold (used by 06 and 07) | — |

# Stage 6: AT-TERF Temporal Layer (`model_training/AT-TERF/`)
1. **`terf_inference.py`** loads `models/terf_wsn_model.joblib` and returns P(attack) = 1 − P(Normal) per window.
2. **`adaptive_trust.py`** updates EWMA trust: H = 0.7·H_prev + 0.3·Composite. Its classifier suspicion is S^c = 0.6·P + 0.4·(1 − H).
   With a **`TrustDeviationMonitor`** (`trust_deviation.py`) the suspicion becomes S = max(S^c, S^dev). Here S^dev = clip(z / 2z*, 0, 1), and z is the z-score of the node's mean Direct Trust over its last 20 windows against the honest baseline. z* is calibrated on honest nodes for 1% node-level false alarms.
3. **`security_decision.py`:**
   - 1 window ≥ 0.50 → SUSPICIOUS;
   - 2 windows (or S ≥ 0.65) → VERIFICATION;
   - 3 consecutive windows → ISOLATION_CANDIDATE.
4. **`neighbor_verification.py`** requires ≥ 3 reports with ≥ 67% agreement. **`node_lifecycle.py`** isolates a node and restores it after 5 normal windows. *(Logic only: neighbour reports are not simulated yet, so every isolation request returns insufficient evidence. End-to-end isolation is semester-8 work.)*
5. **`test_trust_deviation.py`** holds 8 assertion-based checks, including backward compatibility: without a monitor, the engine output is unchanged.

# TERF: Trust-Enhanced Random Forest for WSN Intrusion Detection

This repository contains the capstone project implementation of **Trust-Enhanced Random Forest (TERF)**, an intelligent machine learning intrusion detection system for **Wireless Sensor Networks (WSNs)** modelled on the **WSN-DS** benchmark.

> **Data used in this repository:**
> - **Controlled experiments:** our own simulator (`pipeline/01_simulate_wsn_traffic.py`, seed 42, and the temporal simulators), which borrows WSN-DS's attack classes and column names.
> - **Real-data validation:** the official **WSN-DS** benchmark (`data/WSN-DS.csv`, an NS-2 LEACH simulation) through `pipeline/05` (section 7).
>
> No NS-2 simulation is run in this repository, and no real-world deployment traffic is used.

---

## System Architecture & Pipeline Workflow

```mermaid
flowchart TD
    A["1. WSN Traffic & Attack Simulation<br/>(pipeline/01_simulate_wsn_traffic.py)"] -->|80,000 records| B["2. Dynamic Trust Feature Extraction<br/>• Direct Forwarding Trust<br/>• Energy Depletion Trust<br/>• Control Broadcast Quota Trust<br/>• Composite Multi-factor Trust"]
    B --> C["3. Model Training & Comparison<br/>(pipeline/02_train_and_evaluate_terf.py)"]
    C --> D1["Logistic Regression (Baseline)"]
    C --> D2["Decision Tree (Interpretable Baseline)"]
    C --> D3["Standard Random Forest (Raw 15 features)"]
    C --> D4["Trust-Enhanced Random Forest - TERF<br/>(15 Network + 4 Trust features)"]
    C --> R["Robustness & significance<br/>(pipeline/03_robustness_eval.py)"]
    D4 --> E["4. Artifacts & Benchmark Reports<br/>• results/terf_model.joblib<br/>• results/cyberattack_report.txt<br/>• results/cyberattack_model_comparison.csv"]
    D4 --> F["5. Live Security Operations Console<br/>(frontend/server.py 8000, /api/predict loads terf_model.joblib)"]
    C --> X["Research experiments<br/>04 detectability floor · 05 model families + WSN-DS<br/>06 temporal detection + CUSUM · 07 on/off + interference stress test"]
    D4 --> AT["AT-TERF temporal layer<br/>(model_training/AT-TERF: EWMA trust, calibrated<br/>trust-deviation monitor, state machine, isolation)"]
```

---

## 1. Dataset Origin & Cyberattack Specifications (WSN-DS)

The intrusion detection framework in this project is based on the **WSN-DS (Wireless Sensor Network Dataset for Intrusion Detection)** benchmark.

* **Original Research Paper:**
  > Almomani, I., Al-Kasasbeh, B., & Al-Akhras, M. (2016). *“WSN-DS: A Dataset for Intrusion Detection Systems in Wireless Sensor Networks.”* Journal of Sensors, Volume 2016, Article ID 4731953. [doi:10.1155/2016/4731953](https://doi.org/10.1155/2016/4731953)
* **Official Kaggle Distribution:** [https://www.kaggle.com/datasets/bassamkasasbeh1/wsnds](https://www.kaggle.com/datasets/bassamkasasbeh1/wsnds) (by Dr. Bassam Al-Kasasbeh).
* **Protocol Environment (of the original WSN-DS):** simulated in **NS-2 (Network Simulator 2)** using the **LEACH (Low-Energy Adaptive Clustering Hierarchy)** routing protocol with 100 wireless sensor nodes, 374,661 records.
* **Our data:** `pipeline/01_simulate_wsn_traffic.py` draws each attack class from its own NumPy distributions (ranges in the table below). It is a WSN-DS-*inspired* simulator, not an NS-2 reproduction.

### The 4 Specific Cyberattacks in WSN-DS

WSN-DS is a single, unified tabular dataset containing **Normal traffic** alongside **4 specific routing/DoS cyberattacks**:

| Attack Category | Mechanism in WSN-DS Paper | Implementation in [`pipeline/01_simulate_wsn_traffic.py`](pipeline/01_simulate_wsn_traffic.py) |
| :--- | :--- | :--- |
| **1. Normal** | Nodes form clusters periodically, send data to their Cluster Head (CH), and conserve battery power. | Forwarding ratio $90\\%–98\\%$, Beta(1.5, 20) wireless background loss (mean ≈ $7\\%$, 95% of values below ≈ $18\\%$; a modelling assumption, see `pipeline/09`), normal energy depletion. |
| **2. Blackhole** | A compromised node advertises optimal zero-cost routing, attracts traffic from member nodes, and **silently drops 100% of received data packets**. | `DATA_D` (Dropped) $\approx 92\\%–100\\%$, `DATA_F` (Forwarded) $\approx 0$. Direct Trust collapses to $\approx 0.04$. |
| **3. Grayhole** *(Selective Forwarding)* | The attacker selectively drops $30\\%–60\\%$ of data packets to disrupt communication while evading naive packet-drop thresholds. | `DATA_D` between $28\\%–62\\%$. Mimics congested channel loss to specifically evaluate whether TERF's trust evaluation layer exposes it. |
| **4. Flooding** | During cluster setup, the attacker broadcasts massive bursts of fake Advertisement (`ADV`) and Join (`JOIN`) control packets to exhaust neighbor buffers and battery. | Control packet count spikes ($45–200$ control packets/round), buffer overflow drops, rapid battery drain ($0.40–0.85$ J). Control Trust collapses to $\approx 0.08$. |
| **5. Scheduling** *(TDMA)* | In the steady-state transmission phase, the attacker transmits outside its designated TDMA time slot, colliding with legitimate member nodes. | Broadcasts out of slot, causing channel contention, desynchronization, and elevated collision rates ($16\\%–38\\%$). |

---

## 2. Feature Schema (Direct WSN-DS Mapping)

The dataset generated by [`pipeline/01_simulate_wsn_traffic.py`](pipeline/01_simulate_wsn_traffic.py) uses WSN-DS-style column names for its 15 network features. The schema is **not** identical to the Kaggle file (for example, WSN-DS has `Data_Sent_To_BS` and consumed energy rather than `DATA_F` / `DATA_D` / residual `Energy`):

| Feature Name | Description under LEACH Protocol |
| :--- | :--- |
| `Node_ID` | Sensor node identifier ($1$ to $100$) |
| `Time` | Simulation timestamp (seconds) |
| `Is_CH` | Binary flag ($1$ if Cluster Head, $0$ if Member Node) |
| `who_CH` | ID of the node's assigned Cluster Head |
| `Dist_To_CH` | Distance between node and Cluster Head |
| `Rank` | Routing order/depth in tree |
| `ADV_S` / `ADV_R` | Advertisement packets Sent / Received (cluster formation) |
| `JOIN_S` / `JOIN_R` | Join Request packets Sent / Received by Cluster Head |
| `SCH_S` / `SCH_R` | TDMA Schedule packets Sent / Received |
| `DATA_S` | Data packets generated and sent by the node |
| `DATA_R` | Transit data packets received from other nodes |
| `DATA_F` | Data packets successfully forwarded toward the sink |
| `DATA_D` | Data packets dropped (attack, queue overflow, or collision) |
| `Energy` | Current remaining battery energy (Joules, max 2.0J) |
| `Attack_Type` | Ground-truth label: `Normal`, `Blackhole`, `Grayhole`, `Flooding`, `Scheduling` |
| `Cluster_ID` | LEACH cluster partition identifier ($1$ to $5$) |
| `Window` | Discrete observation window / round ($1$ to $10$, covering $360\text{s}$ each) |
| `Suspicion_Score` | Normalized anomaly suspicion metric ($1.0 - \text{Composite\\_Trust}$) |
| `Security_State` | Active defense state: `NORMAL`, `SUSPICIOUS`, `VERIFICATION`, `ISOLATION_CANDIDATE` |

---

## 3. Dynamic Trust Score Formulation (TERF)

From raw WSN packet metrics, 4 dynamic trust scores are calculated to augment the machine learning feature space:

1. **Direct Forwarding Trust:**
   $$\text{Direct Trust} = \frac{\text{DATA\\_F}}{\text{DATA\\_R} + \epsilon}$$
   *(Normal: $\approx 0.93$; Grayhole: $\approx 0.55$; Blackhole: $\approx 0.04$)*

2. **Energy Trust:**
   $$\text{Energy Trust} = \frac{\text{Residual Energy}}{\text{Initial Energy}}$$

3. **Control Quota Trust:**
   $$\text{Control Trust} = 1.0 - \left(\frac{\text{Control Packets}}{\text{Total Packets}} \times 1.6\right)$$
   *(Normal: $\approx 0.91$; Flooding: collapses to $\approx 0.08$)*

4. **Composite Trust (TERF Multi-factor Fusion):**
   $$\text{Composite Trust} = 0.50 \times \text{Direct Trust} + 0.30 \times \text{Control Trust} + 0.20 \times \text{Energy Trust}$$

---

## 4. Benchmark Performance: Standard Classifiers vs. TERF

Evaluated on 16,000 held-out test records (80/20 stratified split, seed 42, of the 80,000 **synthetic** records). Source: `results/cyberattack_model_comparison.csv`.

| Model | Feature Set | Accuracy | Macro Recall | Macro F1 | Normal FPR | Latency* |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| **Logistic Regression** | Raw Network (15 features) | 99.49% | 99.28% | 99.29% | 0.36% | 0.0001 ms |
| **Decision Tree** | Raw Network (15 features) | 99.48% | 99.43% | 99.27% | 0.48% | 0.0000 ms |
| **Standard Random Forest** | Raw Network (15 features) | 99.49% | 99.51% | 99.30% | 0.50% | 0.0009 ms |
| **Trust-Enhanced RF (TERF)** | **Network + Trust Scores** | **99.62%** | **99.78%** | **99.48%** | **0.47%** | **0.0008 ms** |

\*Batch prediction time divided by the number of test rows on a PC; not single-sample or on-device latency.

### Key Result: Grayhole Selective Forwarding Detection
* **Standard Random Forest:** Grayhole Recall = **98.05%**, F1 = **96.87%** (25 of 1,280 Grayhole rows missed)
* **Trust-Enhanced Random Forest (TERF):** Grayhole Recall = **99.38%**, F1 = **97.66%** (8 missed)
  *(+1.33 pp recall, 68% fewer missed Grayhole rows. Grayhole precision is 96.0%: 53 Normal rows are flagged as Grayhole.)*
* **Blackhole, Flooding, Scheduling:** 100.0% precision and recall for both Random Forests.

### Robustness & Significance (`pipeline/03_robustness_eval.py`)
Repeated stratified 5-fold CV × 10 repeats (50 paired folds) on the same dataset; source `results/robustness_report.txt`:

| Model | Accuracy | Macro F1 | Grayhole Recall | Normal FPR |
| :--- | :---: | :---: | :---: | :---: |
| Standard RF (15 raw) | 99.57 ± 0.05 | 99.41 ± 0.07 | 98.09 ± 0.48 | 0.39 ± 0.06 |
| RF + DropRatio (15 raw + `DATA_D/DATA_R`) | 99.69 ± 0.03 | 99.58 ± 0.04 | 99.83 ± 0.11 | 0.42 ± 0.05 |
| TERF (15 raw + 4 trust) | 99.69 ± 0.04 | 99.57 ± 0.05 | 99.77 ± 0.14 | 0.42 ± 0.05 |

* **TERF vs Standard RF:** TERF is better in all 50 folds on accuracy, macro F1 and Grayhole recall (Nadeau–Bengio corrected t-test p < 1e-5; McNemar on the seed-42 split p = 1.95e-4). Normal FPR is slightly **higher** for TERF (+0.03 pp, p = 0.02).
* **TERF vs RF + DropRatio:** no significant difference (corrected t-test p > 0.3). The gain comes from giving the forest a drop/forward **ratio** feature; the other trust scores add nothing measurable on this data.
* The synthetic classes are separable by design: a single `Direct_Trust < 0.75` rule catches every Grayhole row at 0.84% Normal FPR. Section 7 therefore adds real WSN-DS validation and a detectability analysis.

---

## 5. Directory Structure

```text
.
├── docs/
│   ├── architecture.md            # System architecture and theoretical design
│   ├── frontend.md                # Interactive console architecture and feature guide
│   ├── end_to_end_codebase_flow.md# Detailed data flow from simulator to frontend
│   └── novelty_proof_and_defense.md# Academic proof, Grayhole analysis & defense Q&A
├── frontend/
│   ├── index.html                 # Comprehensive WSN Security Operations Console
│   └── server.py                  # Zero-dependency local web server (Python stdlib)
├── pipeline/
│   ├── 01_simulate_wsn_traffic.py # Synthetic WSN-DS-style traffic & trust engineering
│   ├── 02_train_and_evaluate_terf.py # Multi-model training, benchmarking & report generation
│   ├── 03_robustness_eval.py      # Repeated CV, ablation & significance tests
│   ├── 04_detectability_curve.py  # Single-window detectability floor (incl. best possible rule)
│   ├── 05_model_family_baselines.py # 5 model families x Raw/+Ratio/+Trust; synthetic and WSN-DS
│   ├── 06_temporal_detectability.py # Temporal detection: AT-TERF, deviation monitor, CUSUM
│   ├── 07_at_terf_v2_stress.py    # On/off attackers + interference stress test
│   ├── 08_predict_dataset.py      # TERF prediction for every dataset row (feeds the console)
│   ├── 09_noise_sensitivity.py    # Do the detectability results survive other honest-loss assumptions?
│   ├── 10_wsnbfsf_node_grouped.py # WSN-BFSF (2023): row vs node-grouped CV, with and without node IDs
│   ├── 11_benchmark_audit_table.py # Paper table: row vs node split, mean ± sd, from the 05/10 fold files
│   └── cusum_baseline.py          # One-sided CUSUM baseline used by 06 and 07
├── results/                       # Benchmark outputs and trained models
│   ├── wsn_attack_simulation.csv  # 80,000 synthetic WSN records with trust scores
│   ├── terf_model.joblib          # Trained TERF model artifact (scikit-learn 1.7.2, includes test-row indices)
│   ├── terf_predictions.csv       # TERF prediction per dataset row + train/test split (pipeline/08)
│   ├── terf_predictions_meta.json # Provenance (model/dataset SHA-256) and test/train accuracy
│   ├── cyberattack_report.txt     # Benchmark summary report
│   ├── cyberattack_model_comparison.csv # Cross-model metrics
│   ├── cyberattack_per_class_metrics.csv # Per-attack class breakdown
│   ├── robustness_* , detectability_* , model_family_* # Outputs of pipeline/03-05 (model_family_*_node_* = node-grouped split)
│   ├── temporal_detectability* , at_terf_v2_stress* , wsnds_protocol_check.txt # Outputs of 06-07 and the WSN-DS protocol check
│   ├── wsnbfsf_node_grouped_*     # Output of pipeline/10
│   └── benchmark_audit_table.{csv,md} # Output of pipeline/11
├── data/WSN-DS.csv                # Official WSN-DS (download from Kaggle; do not commit)
├── data/WSN-BFSF.csv              # WSN-BFSF, 2023 (Kaggle celilokur/wsnbfsfdataset; rename WSNBFSFdataset.csv; do not commit)
├── model_training/                # Notebooks, notebook-trained models, AT-TERF temporal layer
│   └── AT-TERF/trust_deviation.py # Calibrated trust-deviation monitor (+ test_trust_deviation.py)
├── backend/index.js               # Express API over the AT-TERF output CSV (prototype, not connected; semester 8)
└── requirements.txt               # Python package dependencies
```

---

## 6. Environment Setup & Execution

### Setup Environment
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### Step 1: Simulate WSN Network Traffic & Attacks
```bash
python3 pipeline/01_simulate_wsn_traffic.py
```
*Generates 80,000 records with realistic wireless noise, packet forwarding/dropping distributions, 5-cluster topology, 10 observation windows, and dynamic trust scores.*

### Step 2: Train and Benchmark TERF
```bash
python3 pipeline/02_train_and_evaluate_terf.py
```
*Trains Logistic Regression, Decision Tree, Standard Random Forest, and TERF. Saves reports and model artifacts into `results/`.*

### Step 2b (optional): Robustness & Significance
```bash
python3 pipeline/03_robustness_eval.py
```
*Runs 50 paired CV folds (Std RF vs RF + DropRatio vs TERF) plus McNemar and corrected t-tests. Writes `results/robustness_*` only; takes a few minutes.*

### Step 2c: Predict Every Row for the Console
```bash
.venv/bin/python pipeline/08_predict_dataset.py
```
*Runs the saved TERF model over all 80,000 rows and writes `results/terf_predictions.csv` plus `results/terf_predictions_meta.json`. Re-run it whenever step 1 or 2 is re-run; the server refuses to serve predictions whose SHA-256 no longer matches the current model and dataset.*

### Step 3: Launch the Live Security Operations Console
```bash
.venv/bin/python frontend/server.py 8000
```
The console must be opened through the server (not as a `file://` page). It shows only real data: if the dataset cannot be loaded it displays a "Dataset not loaded" notice, and if predictions are missing or stale it says so instead of estimating them.
Use the project `.venv` Python so the sandbox can load `results/terf_model.joblib` for live inference (with plain `python3` and no scikit-learn installed, the sandbox shows a labelled rule-based fallback). Open **[http://localhost:8000](http://localhost:8000)** in your browser to access the full-featured dashboard:
* **Cluster-Level Monitoring (5 Clusters):** Individual health cards for LEACH Clusters 1 through 5, tracking Cluster Heads (Nodes 10, 30, 50, 70, 90), member node status, average historical trust, average suspicion, and interactive per-node inspection.
* **Attack-Type Distribution:** Interactive visualization of ground-truth distributions (`Normal`, `Blackhole`, `Grayhole`, `Flooding`, `Scheduling`) with exact counts and percentages.
* **Security-State Distribution:** Breakdown of the 4 autonomous defense policy states (`NORMAL`, `SUSPICIOUS`, `VERIFICATION`, `ISOLATION_CANDIDATE`).
* **Model Predictions vs Ground Truth:** Accuracy, misclassification count, mean confidence and a clickable 5×5 confusion matrix from the trained TERF model's predictions (`pipeline/08`). Defaults to the 16,000 held-out test rows; an "All rows" toggle includes training rows, with both accuracies shown side by side.
* **Observation Window Filtering:** Dual range sliders (Windows 1 to 10 covering 0–3,600s simulation time) with instant dynamic recalculation of all charts, cluster stats, and node activity tables from actual CSV records.
* **Forensic Activity Log:** Searchable, sortable telemetry table with live inspection by Node ID, attack type, or security state, plus the TERF prediction, its confidence, a ✓/✗ against ground truth and the row's train/test split (filter: misclassified only, correct only, or by predicted class).
* **Benchmarks & Sidebar Figures from Result Files:** The classifier table (accuracy, macro recall/F1, Grayhole recall, Normal FPR, ms/sample), the sidebar latency and the footer are read from `results/cyberattack_*` via `/api/benchmarks`; node and cluster counts are counted from the loaded dataset. No metric is typed into the page.
* **Export & Reporting:** One-click CSV exports for filtered records, cluster statistics, attack distribution, security states, and a downloadable executive Markdown audit report.
* **Manual Attack Sandbox (live model inference):** Seven sliders (`DATA_R`, `DATA_F`, `ADV_S`, `JOIN_S`, `SCH_S`, `SCH_R`, `Energy`) are sent to `/api/predict`, which runs the trained TERF model and returns class probabilities. Presets are the median row of each class in the dataset; features without a slider are held at typical Normal values.
* **Live Stream (real rows, live inference):** Replays real dataset rows in time order (all traffic, or one ground-truth class, within the observation window) about 5 per second. Each row is classified live by TERF through `/api/predict-row` using all 19 of its real features; the panel shows the row, node, time, train/test split, ground truth vs prediction (✓/✗) and server inference time. If the server cannot answer, the stream stops and says why.

*(For detailed architectural documentation, see [`docs/frontend.md`](docs/frontend.md)).*

---

## 7. Real-Data Validation on the Official WSN-DS Dataset

Download `WSN-DS.csv` from [Kaggle](https://www.kaggle.com/datasets/bassamkasasbeh1/wsnds) to `data/WSN-DS.csv`, then:
```bash
python3 pipeline/05_model_family_baselines.py --dataset wsnds_ch --repeats 2   # cluster heads only
python3 pipeline/05_model_family_baselines.py --dataset wsnds_full --repeats 1 # full dataset (slow: ~1 h with the MLP)
# node-grouped split: no sensor node (id % 1000) in both train and test; writes model_family_<dataset>_node_*
python3 pipeline/05_model_family_baselines.py --dataset wsnds_ch --split node
python3 pipeline/05_model_family_baselines.py --dataset wsnds_full --split node
```
(`pipeline/05` trains on integer class codes because scikit-learn 1.7.2's `MLPClassifier(early_stopping=True)` crashes on string labels. The committed row-split results predate that pin; the node-split results were produced with 1.7.2.)

`pipeline/02` cannot read WSN-DS directly, because its columns differ (no `DATA_F`, `DATA_D` or residual `Energy`). The loader in `pipeline/05`:
- removes 8,873 duplicate rows;
- drops the identifiers `id` and `who CH`;
- derives a forwarding ratio `Data_Sent_To_BS / (DATA_R + 1)`, Control Trust (same formula) and Energy Trust (`1 − consumed energy / 5 J`).

**Key results:**
- Grayhole recall is 97.2–98.5%, in line with published tree ensembles.
- Trust/ratio features significantly help Logistic Regression (+8 pts on cluster heads) but not tree ensembles, gradient boosting or MLPs.
- Restricted to cluster heads, normal false alarms rise from 0.15% to about 5% (Random Forest, 10 folds: 4.90 ± 0.47%; single 5-fold run in `results/wsnds_protocol_check.txt`: 4.77%).

WSN-DS merges simulation runs without a run identifier, so per-node temporal tests are not possible on it.

### Benchmark audits: node-grouped validation and the newer WSN-BFSF dataset
Published WSN intrusion results split **rows** at random, so the same sensor appears in training and test. We repeated the experiments with **node-grouped** cross-validation: test nodes are never seen in training.

**WSN-DS (2016) holds.** In WSN-DS, `id` = phase × 1000 + node (0–99), and attacks follow the rotating cluster-head role rather than fixed nodes. Grouping on the node changes Random Forest, Decision Tree, Logistic Regression and HistGradientBoosting metrics by at most 0.65 pts. The MLP varies most (up to 2.8 pts Grayhole recall on cluster heads). Random Forest, Raw features:

| | Row split | Node split |
|---|---|---|
| Full: Grayhole recall / Normal FPR | 97.12% / 0.15% | 97.07% / 0.15% |
| Cluster heads: Grayhole recall / Normal FPR | 97.86% / 4.90% | 97.78% / 5.01% |

Fold counts: full-dataset row split 5 folds, all others 10. With mean ± sd for every model and feature set: `results/benchmark_audit_table.md`, built by `pipeline/11_benchmark_audit_table.py`.

The cluster-head finding therefore does not depend on node identity. The trust-feature gain for Logistic Regression also survives (+5.5 pts Grayhole recall on the full dataset, p = 2.7e-5). The tree models' gains are tiny (+0.2–0.4 pts) and their p-values move either side of 0.05 between splits, so we claim **no** significant gain for them.

**WSN-BFSF (2023) does not.** WSN-BFSF (Dener, Okur et al., *IEEE IoT Journal* 11(2), 2024, doi:10.1109/JIOT.2023.3292209) is the most recent public WSN attack dataset we found: NS-2, 200 nodes, 312,106 packet-event rows, classes normal / Blackhole / Flooding / Forwarding (selective forwarding). `pipeline/10` shows:
- **Labels mark node identity.** Every row from 8 Blackhole and 5 Forwarding nodes carries the attack label, including their routine traffic. Flooding marks rows whose source is node 18. A lookup on these IDs, with no learning, scores 99.16% accuracy.
- **Without the identity columns, the attacks are nearly undetectable** (Random Forest, 2 × 5 folds per split):

| Features | Split | Accuracy | Macro F1 | Blackhole recall | Forwarding recall | Flooding recall |
|---|---|---|---|---|---|---|
| All 17 columns (as published) | row | 99.92% | 99.6% | 98.8% | 98.9% | 99.99% |
| No identity columns | row | 94.0% | 53.9% | 0.9% | 11.1% | 99.9% |
| No identity columns | node | 93.6% | 50.3% | 0.4% | 4.6% | 99.6% |

  Accuracy is misleading here: 84.2% of rows are normal.
- **TERF's features cannot be computed.** The trace has send / receive / forward events only, apparently Event codes 1 / 2 / 4. The dataset is undocumented, so this mapping is inferred. There are no drop events, and data packets are never logged as received, so there is no per-node drop ratio.

**Conclusion:** we keep WSN-DS as the main real-data benchmark and report WSN-BFSF as a benchmark audit. Its near-perfect published accuracy comes from node identity, not attack behaviour. RPL-TRACE (IEEE DataPort, 2026) covers Grayhole, but needs a subscription and is not yet validated by its authors.

### Further experiments
| Script | Question | Output |
| :--- | :--- | :--- |
| `pipeline/04_detectability_curve.py` | How low can a Grayhole drop rate go before single-window models miss it? | `results/detectability_*` |
| `pipeline/06_temporal_detectability.py` | Does temporal trust (incl. the AT-TERF deviation monitor and a CUSUM baseline, `pipeline/cusum_baseline.py`) catch low-rate droppers? | `results/temporal_detectability*` |
| `pipeline/07_at_terf_v2_stress.py` | Does the AT-TERF deviation monitor stay safe under on/off attacks and interference? | `results/at_terf_v2_stress*` |
| `pipeline/09_noise_sensitivity.py` | Do the detectability results hold if honest links are cleaner or noisier than Beta(1.5, 20) (mean loss 3–30%)? | `results/noise_sensitivity*` |

### AT-TERF temporal layer and key temporal results
`model_training/AT-TERF/` turns per-window TERF outputs into per-node security states:
- EWMA historical trust;
- a 3-window confirmation state machine;
- neighbour verification and node lifecycle (isolate / recover). These are logic only: neighbour reports are not simulated yet, so no node is actually isolated (semester 8).

**The fix:** the original suspicion score followed the classifier's attack probability, so it was blind to low-rate Grayhole nodes. A **calibrated trust-deviation monitor** (`trust_deviation.py`) now adds a z-test on each node's mean forwarding trust over its last 20 windows. Its threshold is calibrated on honest nodes only, for about 1% node-level false alarms.

| Result (synthetic temporal data) | Value |
|---|---|
| Best possible **single-window** rule at 1% false alarms, nodes dropping 15% | detects only **1.3%** (`pipeline/04`) |
| AT-TERF (original), 15% droppers within 10 windows | 0% |
| **AT-TERF + deviation**, 15% droppers within 10 windows | **95.4%** (honest-node FPR 0.65%) |
| Calibrated CUSUM baseline, same setting | 82.4% (FPR 0.30%) |
| On/off + interference stress test: isolation recall, original → fixed | 67% → **92%** (honest-node record FPR 0.02% → 0.04%; CUSUM alone 93%, median delay 4 vs 2 windows) |
| Monitor cost | 20 values per node (160 bytes), ~3.5 µs per update |

The temporal results are on simulated data: WSN-DS cannot be split into per-node sequences.

**These numbers depend on the honest-loss assumption** (Beta(1.5, 20), hand-set, not fitted to measured traces). `pipeline/09` reruns them with honest loss averaging 3%, 7% (narrow, default, wide), 13%, 20% and 30%. This range covers link loss measured on real motes (Zhao & Govindan, SenSys 2003: indoors, half of the links lost more than 10% and a third more than 30%). The absolute numbers move a lot (15% droppers caught after 10 windows: 0–100%; single-window 50% point: 11% to 77%), but in every setting the deviation monitor detects lower drop rates than the best single-window rule, is at least as good as CUSUM, and keeps honest-node false alarms near 1% (0.6–1.5% after 30 windows).

---

### This semester (Semester 7) vs next semester (Semester 8)

| Item | When |
| :--- | :--- |
| Simulator, trust features, TERF + baselines, robustness and significance tests | ✅ This semester |
| Detectability floor, model families, WSN-DS validation (full + cluster heads) | ✅ This semester |
| Node-grouped validation on WSN-DS; WSN-BFSF (2023) benchmark audit | ✅ This semester |
| AT-TERF + calibrated trust-deviation monitor, CUSUM baseline | ✅ This semester |
| Dashboard + sandbox with live model inference | ✅ This semester |
| Dashboard shows only real data: per-row model predictions, confusion matrix, live stream replaying real rows | ✅ This semester |
| Research paper (Springer draft; rewrite and Q3 submission) | ◐ This semester, in progress |
| Neighbour verification / isolation running end to end (simulated neighbour reports) | 🟣 Semester 8 |
| AT-TERF results in the dashboard (`backend/index.js` + `package.json`) | 🟣 Semester 8 |
| SHAP explanations | 🟣 Semester 8 |
| Edge / TinyML export and on-device measurement | 🟣 Semester 8 |
| Real per-node traces (NS-3/Cooja), adaptive attackers, classifier + CUSUM hybrid | ⚪ Research extension (optional) |

## 8. Interactive Frontend Architecture & Data Flow

The dashboard operates via an in-memory client-side analytics pipeline:

```mermaid
flowchart LR
    A["results/wsn_attack_simulation.csv<br/>(80,000 WSN records)"] -->|Served via HTTP GET| B["frontend/server.py<br/>(Port 8000)"]
    M["results/terf_model.joblib"] -->|Loaded at startup| B
    B -->|POST /api/predict| S["Manual Sandbox<br/>(live TERF inference)"]
    B -->|Ingested in ~15ms| C["frontend/index.html<br/>(In-Memory Client Engine)"]
    C --> D1["Observation Window Filter<br/>(Windows 1–10 / 0–3600s)"]
    D1 --> E1["5-Cluster Health Engine<br/>(CH Nodes: 10, 30, 50, 70, 90)"]
    D1 --> E2["Attack Distribution<br/>(Normal, Blackhole, Grayhole, Flooding, Scheduling)"]
    D1 --> E3["Security State Policy<br/>(NORMAL, SUSPICIOUS, VERIFICATION, ISOLATION)"]
    D1 --> E4["Forensic Activity Table<br/>(Interactive Search & Pagination)"]
    E1 & E2 & E3 & E4 --> F["Multi-Format Export Engine<br/>• Filtered CSV<br/>• Cluster Stats CSV<br/>• Executive Audit Report (.md)"]
```

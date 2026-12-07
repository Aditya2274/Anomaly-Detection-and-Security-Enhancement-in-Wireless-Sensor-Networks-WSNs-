# TERF Security Operations Console — Frontend Architecture & Operation Guide

This document provides a comprehensive technical walkthrough of the **TERF (Trust-Enhanced Random Forest)** Interactive Security Operations Console, its integration with the underlying WSN dataset, and the specific mechanics of the cluster-level monitoring, attack distribution, security state classification, temporal window filtering, and forensic export engines.

---

## 1. System Overview & Design Philosophy

The TERF Security Operations Console is a high-performance, responsive single-page web dashboard designed for real-time monitoring and forensic analysis of **Wireless Sensor Networks (WSNs)** under the **LEACH (Low-Energy Adaptive Clustering Hierarchy)** routing protocol.

### Key Architectural Characteristics
* **Zero External Dependencies**: Operates with zero npm or third-party web frameworks. The server runs on Python's built-in `http.server.HTTPServer`, and the client uses modern vanilla JavaScript (ES6+), HTML5 Canvas, and modern CSS3 custom properties.
* **In-Memory Analytics**: The full dataset of **80,000 WSN records** (~7.35 MB) is ingested by the browser over localhost in ~15 ms and parsed into structured typed memory in ~35 ms. This enables 60 FPS real-time client-side temporal filtering, cluster aggregation, and instant search queries without requiring complex backend database engines or interrupting active network traffic.
* **Persistent Dark Navy Theme**: Built with an academic/research command center aesthetic utilizing high-contrast, accessible status colors (`--good: #2fd08c`, `--warn: #ffb545`, `--verify: #4fa3ff`, `--alert: #ff5d68`).

---

## 2. Core Dashboard Subsystems & Features

### Task 1: Cluster-Level Monitoring (All Five Clusters)
Under the LEACH protocol, the 100 sensor nodes in the WSN are partitioned into **5 distinct clusters**, each managed by an elected **Cluster Head (CH)**:
* **Cluster 1**: Nodes 1–20 (Designated Cluster Head: **Node 10**)
* **Cluster 2**: Nodes 21–40 (Designated Cluster Head: **Node 30**)
* **Cluster 3**: Nodes 41–60 (Designated Cluster Head: **Node 50**)
* **Cluster 4**: Nodes 61–80 (Designated Cluster Head: **Node 70**)
* **Cluster 5**: Nodes 81–100 (Designated Cluster Head: **Node 90**)

#### Displayed Cluster Metrics:
1. **Cluster ID** and **Cluster Head ID Badge**.
2. **Cluster Health Score (%)**: Calculated as `round(Average_Trust * 100)`. Color-coded as Healthy (Emerald $\ge 80\\%$), Degraded (Amber $60\\%-79\\%$), or Critical (Crimson $< 60\\%$).
3. **Total Sensor Nodes & Observation Count**: Displays the 20 member nodes and the exact count of observations within the selected observation window.
4. **Security State Breakdown**: Micro-pills displaying counts of `NORMAL (N)`, `SUSPICIOUS (S)`, `VERIFICATION (V)`, and `ISOLATION_CANDIDATE (I)` nodes.
5. **Average Historical Trust**: Rolling composite trust index ($0.000$ to $1.000$).
6. **Average Suspicion Score**: Normalized suspicion index calculated as $1.0 - \text{Composite\\_Trust}$.
7. **Interactive Cluster Node Inspector**: Clicking any cluster card highlights the cluster and reveals all 20 individual sensor nodes in a grid, showing each node's role (CH or Member), trust index, security state, and packet forwarding behavior.

---

### Task 2: Attack-Type Distribution
The console renders an interactive horizontal bar chart and detailed legend based on the actual ground-truth `Attack_Type` values in the dataset:
* **🟢 Normal Traffic**: Standard multi-hop LEACH data forwarding.
* **🔴 Blackhole Attack**: 100% transit packet drop (`DATA_F = 0`).
* **🟠 Grayhole Attack**: Stealthy selective packet dropping ($30\\%-60\\%$ loss).
* **🟣 Flooding Attack**: Massive bursts of control packets (`ADV_S` / `JOIN_S`) exhausting battery.
* **🔵 Scheduling Attack**: Out-of-slot TDMA transmissions causing collisions.

Each attack bar shows exact sample counts and percentage share. Clicking any attack type in the legend automatically filters the forensic node activity table to display only observations matching that attack.

---

### Task 3: Security-State Distribution
Visualizes the distribution of the active security defense policy using the actual `Security_State` column from the CSV records:
* **NORMAL (`#2fd08c`)**: $\text{Composite Trust} \ge 0.75$. Node is authorized to route packets toward the Sink.
* **SUSPICIOUS (`#ffb545`)**: $0.55 \le \text{Composite Trust} < 0.75$. Node is placed on Watch; traffic is rerouted through verified alternate paths.
* **VERIFICATION (`#4fa3ff`)**: $0.40 \le \text{Composite Trust} < 0.55$. Node is subjected to multi-hop challenge and cryptographic verification probes.
* **ISOLATION_CANDIDATE (`#ff5d68`)**: $\text{Composite Trust} < 0.40$. Node routing permissions are revoked, and the node is quarantined from the topology.

*These are the **intended** responses of each state. The console labels and counts states; it does not reroute traffic, probe or quarantine nodes. Enforcing responses (with neighbour verification and isolation) is semester-8 work.*

Clicking any security state filters the activity log table to inspect all quarantined or suspicious node records.

### Model Predictions vs Ground Truth
Sections 1–3 above describe the **simulation's own labels and formula trust scores**; none of them involves the trained model. This card (section 02 of the console) shows what the trained TERF model predicts for each row, loaded from `results/terf_predictions.csv` (written by `pipeline/08_predict_dataset.py`):
* **Scope toggle**: *Unseen test rows* (default: the 16,000 rows the model never saw in training, the only fair accuracy estimate) or *All rows* (adds the 64,000 training rows). Both accuracies are shown side by side in the explanatory note.
* **KPIs**: rows evaluated, accuracy, misclassified count (links to the forensic log filtered to mistakes), mean confidence (share of trees voting for the winning class).
* **Confusion matrix**: rows = true class, columns = predicted class, plus per-class recall. Clicking a cell filters the forensic log to exactly those rows.
* **Provenance**: generation time, scikit-learn version and model SHA-256. The server checks the SHA-256 of the model and dataset against the prediction file's metadata; if either changed, the card says "Model predictions unavailable" with the reason and the command to regenerate. Nothing is estimated in their place.

All figures follow the observation-window slider. See [frontend_real_data_fix_report.md](frontend_real_data_fix_report.md) for the full write-up.

### Live Packet Stream (Section ③)
* **Source**: real rows of `results/wsn_attack_simulation.csv`, replayed in time order about 5 per second, restricted to the observation window. Scenario buttons choose *All traffic* or one ground-truth class (Normal, Blackhole, Grayhole, Flooding, Scheduling).
* **Classification**: every row is sent to `/api/predict-row`, which runs TERF on that row's 19 real features. The verdict, its confidence and server inference time are shown, with the ground truth and a ✓/✗, and a cross-check against `results/terf_predictions.csv`.
* **Policy action**: the trust policy state from the row's composite trust (same thresholds as Task 3); it is labelled as a trust-policy action, not a model output.
* **Waveforms**: `DATA_F`, `DATA_D`, control packets (`ADV_S + JOIN_S + SCH_S`) and composite trust of the replayed rows.
* **No fallback**: if the server cannot answer, the stream stops with "Live TERF inference unavailable" and the reason; nothing is generated in its place.

---

### Interactive Manual Telemetry Input & Cyberattack Sandbox
Section ④ lets operators and evaluators test arbitrary packet scenarios against the **trained TERF model** (`results/terf_model.joblib`) through the server's `/api/predict` endpoint:
* **Manual Input Controls (sliders)**:
  * `DATA_R` (received transit packets): $10$ to $400$.
  * `DATA_F` (forwarded packets): $0$ to $400$ (kept ≤ `DATA_R`).
  * `DATA_D` (dropped packets): derived as `DATA_R - DATA_F`, shown with percentage loss.
  * `ADV_S` (advertisements sent): $0$ to $200$; `JOIN_S` (join requests sent): $0$ to $150$.
  * `SCH_S` (TDMA schedules sent): $0$ to $90$; `SCH_R` (TDMA schedules received): $0$ to $40$.
  * `Energy` (residual battery): $0.05$ J to $2.00$ J.
* **Features without a slider** (`Is_CH`, `who_CH`, `Dist_To_CH`, `Rank`, `ADV_R`, `JOIN_R`, `DATA_S`) are held at the median of Normal rows in the dataset, and the panel says so.
* **Presets = class medians** from `results/wsn_attack_simulation.csv`. Model output was verified against direct Python inference:

  | Preset | DATA_R | DATA_F | ADV_S | JOIN_S | SCH_S | SCH_R | Energy | TERF prediction |
  | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | :--- |
  | 🟢 Normal | 124 | 115 | 3 | 3 | 3 | 3 | 1.24 J | Normal (100.0%) |
  | 🔴 Blackhole | 250 | 9 | 3 | 3 | 3 | 3 | 1.21 J | Blackhole (100.0%) |
  | 🟠 Grayhole | 124 | 66 | 3 | 2 | 3 | 3 | 1.23 J | Grayhole (99.7%) |
  | 🟣 Flooding | 126 | 87 | 123 | 88 | 54 | 3 | 0.73 J | Flooding (100.0%) |
  | 🔵 Scheduling | 125 | 90 | 3 | 2 | 31 | 25 | 1.13 J | Scheduling (100.0%) |

* **Diagnostic output**:
  * The model's predicted class, its probability, and every class with probability ≥ 0.5%, plus the inference time.
  * Gauges for Direct Trust ($T_D$), Control Trust ($T_C$), Energy Trust ($T_E$), Composite Trust and Suspicion (1 − Composite), computed with the same formulas as `pipeline/01`.
  * A policy pill from the static composite-trust thresholds (0.75 / 0.55 / 0.40).
* **Fallback:** if the model is not available (e.g. the server was started without scikit-learn), the panel shows a hand-written rule labelled **"Rule-based estimate"** and explains why.
* **"⚡ Inject profile into live stream"** copies the sandbox's current values and model result into the live waveform panel.
* *Note:* the live packet stream's own scenario buttons (Section ③) replay **real dataset rows**, each classified live by TERF through `/api/predict-row` (see "Live Packet Stream" below). An injected sandbox profile is labelled as such in the stream, with its verdict source (TERF or rule-based).

---

### Task 4: Observation Window Filtering
WSN communication occurs across observation windows / simulation rounds. The console partitions the 3,600-second simulation into **10 distinct observation windows** (Windows 1 to 10, each covering 360 seconds).
* **Dual Range Sliders**: Allow continuous selection of `Min Window` and `Max Window`.
* **Quick Presets**:
  * **All Windows (1–10)**: Full simulation overview ($0\text{s} - 3600\text{s}$).
  * **Early Setup (1–3)**: Initial cluster formation and route establishment ($0\text{s} - 1080\text{s}$).
  * **Steady State (4–7)**: Steady-state data transmission ($1080\text{s} - 2520\text{s}$).
  * **Late Phase (8–10)**: Network degradation and battery depletion phase ($2520\text{s} - 3600\text{s}$).
* **Dynamic Recalculation**: Moving the sliders updates:
  1. Window Summary Strip (Records count, Time span, Mean Trust, Mean Suspicion, Quarantined node count).
  2. All 5 Cluster Health Cards & Node Inspector.
  3. Attack-Type Distribution Chart & Legend.
  4. Security-State Distribution Chart & Legend.
  5. Forensic Node Activity Table.
  *Note: All filtering operates strictly on actual parsed CSV records in-memory, without mock or hardcoded numbers. The console must be opened through `frontend/server.py`; if the dataset cannot be loaded (e.g. the page is opened as a `file://` URL) a blocking "Dataset not loaded" notice is shown instead of any data. There is no synthetic fallback. See [frontend_real_data_fix_report.md](frontend_real_data_fix_report.md).*

---

### Task 5: Forensic Activity Log, Interactive Sorting & Pagination
* **Client-Side Pagination**: Real-time rendering with user-selectable page sizes ($15$, $25$, $50$, $100$ records per page). Fast navigation buttons (First, Prev, Page $X$ of $Y$, Next, Last) with record window counters (`Showing 1 to 25 of 80,000 observations`).
* **Multi-Column Interactive Sorting**: Click any column header to sort ascending or descending with visual sort indicators (`▲`/`▼`): Node ID, Cluster, CH ID, Timestamp, Window, `DATA_F`, `DATA_D`, Control Packets, Energy, Attack Type, Composite Trust, Suspicion, or Security State.
* **Granular Multi-Select Filtering**: Direct dropdown filters for Cluster ($1-5$), Attack Type, Security State and TERF prediction (misclassified only, correct only, or a predicted class), combined with a real-time text search query box.
* **Model columns**: "Attack (truth)" is the simulation label; "TERF pred" is the trained model's prediction with ✓/✗ against the truth, "Conf" its confidence, and "Split" whether the row was held out (`test`) or used for training (`train`). These columns show "–" when predictions are unavailable.
* **Sticky Table Headers & Accessible Scoping**: Uses semantic `<table>`, `<caption>`, and `<th scope="col">` with subtle hover highlights and high-contrast color badges.

---

### Task 6: Multi-Format Forensic Export & Executive Reporting
The export panel provides one-click browser downloads generating CSV and Markdown reports dynamically via client-side Blob objects:
1. **📥 Export Filtered Observations to CSV**: Downloads `wsn_filtered_observations_win_{min}_to_{max}.csv` containing all columns for observations in the active window.
2. **📊 Export Cluster Statistics to CSV**: Downloads `wsn_cluster_statistics.csv` containing Cluster ID, CH ID, Total Records, Normal, Suspicious, Verification, Isolation counts, Average Trust, Average Suspicion, and Health Score.
3. **🎯 Export Attack Distribution to CSV**: Downloads `wsn_attack_distribution.csv` with exact counts and percentage shares.
4. **🛡️ Export Security-State Distribution to CSV**: Downloads `wsn_security_state_distribution.csv` with policy classification counts.
5. **📄 Preview & Download Executive Security Report**: Opens a modern accessible `<dialog>` modal showing the complete executive Markdown report preview with one-click **Copy to Clipboard** and **Download Markdown (.md)** buttons.

---

## 3. Design System & Accessibility Engineering

* **Accessible Color & Contrast**: Built according to WCAG AAA/AA contrast specifications.
* **Forced Colors Mode Support**: Incorporates `@media (forced-colors: active)` ensuring clear system color outlines for high-contrast accessibility tools.
* **Retina Display Canvas Graphics**: Uses `window.devicePixelRatio` scaling so all waveforms and horizontal bar charts render at 2x/3x native pixel density without blurriness.
* **Accessible Skip Link**: Allows keyboard users to bypass header navigation directly to `#main-content`.
* **Toast Notification Engine**: Non-blocking toast notifications alert operators when CSV files are exported, presets are loaded, or streams are paused.
* **Responsive Breakpoints**: Seamlessly adapts from desktop (1920px/1440px) to laptop (1024px), tablet (768px), and mobile viewports (375px/390px/430px) without horizontal page overflow.

---

## 4. Server Architecture (`frontend/server.py`)

The server is implemented in [`frontend/server.py`](../frontend/server.py) using standard Python library components:
```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse
```

### Route Table:
| HTTP Method | Route | Description | MIME Type |
| :--- | :--- | :--- | :--- |
| `GET` | `/`, `/index.html` | Serves the console dashboard UI (`frontend/index.html`) | `text/html; charset=utf-8` |
| `GET` | `/wsn_attack_simulation.csv` | Serves the full 80,000-row dataset (`results/wsn_attack_simulation.csv`) | `text/csv; charset=utf-8` |
| `GET` | `/terf_predictions.csv` | TERF prediction per dataset row (`results/terf_predictions.csv`); HTTP 409 with the reason if it no longer matches the model/dataset | `text/csv; charset=utf-8` |
| `GET` | `/api/predict-row?row=N` | Live TERF inference on dataset row `N` with all 19 of its real features → prediction, probabilities, ground truth, correct flag, train/test split, the row's telemetry and trust fields, latency. HTTP 400 for a bad row, 503 if the model or dataset is unavailable | `application/json` |
| `GET` | `/api/benchmarks` | Classifier comparison and per-class metrics read from `results/cyberattack_model_comparison.csv`, `results/cyberattack_per_class_metrics.csv` and the run date from `results/cyberattack_report.txt` (HTTP 404 with the fix if a file is missing). Feeds the Benchmarks table, sidebar latency and footer | `application/json` |
| `GET` | `/api/predictions-meta` | Provenance of the prediction file plus `fresh` / `reason` (SHA-256 check against current model and dataset) | `application/json` |
| `GET` | `/api/model-info` | Model status, feature list, classes, held-constant values | `application/json` |
| `POST` | `/api/predict` | Body `{DATA_R, DATA_F, ADV_S, JOIN_S, SCH_S, SCH_R, Energy}` → TERF class, probabilities, trust scores, latency. Validates types, ranges, `DATA_F ≤ DATA_R`, body ≤ 4 KB (HTTP 400 on bad input, 503 if the model is unavailable) | `application/json` |
| `GET` | `/favicon.ico` | Returns empty 204 No Content | `image/x-icon` |

Static routes need only the standard library. The model endpoint needs numpy, pandas, scikit-learn and joblib, so run the server with the project virtual environment:
```bash
.venv/bin/python frontend/server.py 8000
```
Then navigate to **`http://localhost:8000`** in any modern web browser.

*Note:* `results/terf_model.joblib` was re-saved on 2026-12-07 with scikit-learn 1.7.2 (pinned in `requirements.txt`, the version of all committed results); it predicts the same class as the earlier model on all 80,000 rows and now also stores the held-out test-row indices. If you change the scikit-learn version, re-run `pipeline/02` and `pipeline/08`.

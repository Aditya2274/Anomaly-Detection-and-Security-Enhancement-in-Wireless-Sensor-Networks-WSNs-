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
2. **Cluster Health Score (%)**: Calculated as `round(Average_Trust * 100)`. Color-coded as Healthy (Emerald $\ge 80\%$), Degraded (Amber $60\%-79\%$), or Critical (Crimson $< 60\%$).
3. **Total Sensor Nodes & Observation Count**: Displays the 20 member nodes and the exact count of observations within the selected observation window.
4. **Security State Breakdown**: Micro-pills displaying counts of `NORMAL (N)`, `SUSPICIOUS (S)`, `VERIFICATION (V)`, and `ISOLATION_CANDIDATE (I)` nodes.
5. **Average Historical Trust**: Rolling composite trust index ($0.000$ to $1.000$).
6. **Average Suspicion Score**: Normalized suspicion index calculated as $1.0 - \text{Composite\_Trust}$.
7. **Interactive Cluster Node Inspector**: Clicking any cluster card highlights the cluster and reveals all 20 individual sensor nodes in a grid, showing each node's role (CH or Member), trust index, security state, and packet forwarding behavior.

---

### Task 2: Attack-Type Distribution
The console renders an interactive horizontal bar chart and detailed legend based on the actual ground-truth `Attack_Type` values in the dataset:
* **🟢 Normal Traffic**: Standard multi-hop LEACH data forwarding.
* **🔴 Blackhole Attack**: 100% transit packet drop (`DATA_F = 0`).
* **🟠 Grayhole Attack**: Stealthy selective packet dropping ($30\%-60\%$ loss).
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

Clicking any security state filters the activity log table to inspect all quarantined or suspicious node records.

---

### Interactive Manual Telemetry Input & Cyberattack Sandbox
Located directly in Section ④, the **Manual Cyberattack Sandbox** allows operators, researchers, and evaluators to manually test arbitrary packet scenarios and verify how TERF evaluates trust and classifies attacks:
* **Manual Input Controls (Continuous Sliders & Numeric Fields)**:
  * `DATA_R` (Received transit packets): $10$ to $400$.
  * `DATA_F` (Forwarded packets): $0$ to $400$.
  * `DATA_D` (Dropped packets): Auto-calculated as `DATA_R - DATA_F` and displayed with percentage loss.
  * `Control Packets`: $1$ to $250$ (`ADV_S + JOIN_S + SCH_S`).
  * `Residual Battery Energy`: $0.05\text{ J}$ to $2.00\text{ J}$.
* **Quick Attack Preset Buttons**:
  * **🟢 Normal**: `DATA_R: 120`, `DATA_F: 114` ($5.0\%$ drop), `Control: 10`, `Energy: 1.85J` $\rightarrow$ Classified as `NORMAL TRAFFIC` ($99.8\%$), Policy: `NODE AUTHORIZED`.
  * **🔴 Blackhole**: `DATA_R: 200`, `DATA_F: 0` ($100\%$ drop), `Control: 12`, `Energy: 1.40J` $\rightarrow$ Direct Trust collapses to $0.00$, Classified as `BLACKHOLE ATTACK` ($100.0\%$), Policy: `MALICIOUS NODE ISOLATED`.
  * **🟠 Grayhole**: `DATA_R: 160`, `DATA_F: 88` ($45.0\%$ drop), `Control: 12`, `Energy: 1.55J` $\rightarrow$ Direct Trust degrades to $0.55$, Classified as `GRAYHOLE ATTACK` ($99.4\%$), Policy: `SUSPICIOUS - REROUTING`.
  * **🟡 Flooding**: `DATA_R: 120`, `DATA_F: 75`, `Control: 140`, `Energy: 0.38J` $\rightarrow$ Control Trust collapses to $0.08$, Classified as `FLOODING ATTACK` ($99.9\%$), Policy: `MALICIOUS NODE ISOLATED`.
  * **🟣 Scheduling**: `DATA_R: 130`, `DATA_F: 90`, `Control: 48`, `Energy: 1.25J` $\rightarrow$ Classified as `SCHEDULING ATTACK` ($99.2\%$), Policy: `UNDER VERIFICATION`.
* **Real-time Diagnostic Output**:
  * Live gauges for Direct Trust ($T_D$), Control Trust ($T_C$), Energy Trust ($T_E$), Composite Multi-factor Trust, and Suspicion Score.
  * Natural language diagnostic explanation justifying the prediction.
  * **"⚡ Inject Into Live Waveform Stream" Button**: Immediately forces the live canvas waveforms to plot the custom manual packet values.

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
  *Note: All filtering operates strictly on actual parsed CSV records in-memory, without mock or hardcoded numbers.*

---

### Task 5: Forensic Activity Log, Interactive Sorting & Pagination
* **Client-Side Pagination**: Real-time rendering with user-selectable page sizes ($15$, $25$, $50$, $100$ records per page). Fast navigation buttons (First, Prev, Page $X$ of $Y$, Next, Last) with record window counters (`Showing 1 to 25 of 80,000 observations`).
* **Multi-Column Interactive Sorting**: Click any column header to sort ascending or descending with visual sort indicators (`▲`/`▼`): Node ID, Cluster, CH ID, Timestamp, Window, `DATA_F`, `DATA_D`, Control Packets, Energy, Attack Type, Composite Trust, Suspicion, or Security State.
* **Granular Multi-Select Filtering**: Direct dropdown filters for Cluster ($1-5$), Attack Type, and Security State, combined with a real-time text search query box.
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

The server is implemented in [`frontend/server.py`](file:///Users/aditya/Anomaly-Detection-and-Security-Enhancement-in-Wireless-Sensor-Networks-WSNs-/frontend/server.py) using standard Python library components:
```python
from http.server import BaseHTTPRequestHandler, HTTPServer
import urllib.parse
```

### Route Table:
| HTTP Method | Route | Description | MIME Type |
| :--- | :--- | :--- | :--- |
| `GET` | `/`, `/index.html` | Serves the console dashboard UI (`frontend/index.html`) | `text/html; charset=utf-8` |
| `GET` | `/wsn_attack_simulation.csv` | Serves the full 80,000 WSN dataset (`results/wsn_attack_simulation.csv`) | `text/csv; charset=utf-8` |
| `GET` | `/favicon.ico` | Returns empty 204 No Content | `image/x-icon` |

To run the server:
```bash
python3 frontend/server.py 8000
```
Then navigate to **`http://localhost:8000`** in any modern web browser.

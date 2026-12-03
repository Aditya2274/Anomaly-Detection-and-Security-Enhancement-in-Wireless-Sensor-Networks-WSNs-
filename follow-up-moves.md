# Capstone Evaluation & Strategic Follow-Up Moves: TERF Framework

This document tracks the completion status, strengths, and remaining milestones of our **Trust-Enhanced Random Forest (TERF)** capstone project. We update it and check off items as tasks are resolved.

*Last updated: 3 Dec 2026, after the Q3 revision. Changes are in the working tree and not yet committed.*

---

## 1. Executive Summary & Project Status

* **Semester 7 (research paper):** experiments complete; a Springer-format paper draft exists (`terf_presentation/paper/main.pdf`, 16 pages, 33 verified references). Remaining work is the team's own rewrite, author details, and submission.
* **Semester 8 (product):** the console sandbox already runs live model inference. Remaining:
  * AT-TERF results in the dashboard (connect `backend/index.js`, add its `package.json`);
  * a live stream driven by the model, with SHAP explanations;
  * simulated neighbour reports, so verification, isolation and recovery run end to end;
  * edge / TinyML export;
  * pin scikit-learn 1.7.2.
* **Research extension (optional, Q2 paper):** real per-node traces (NS-3/Cooja), adaptive attackers, classifier + CUSUM hybrid, learned constants.
* **Target venue:** a Q3 journal (Scopus, current SJR); see `terf_presentation/Study_Plan.md` §12.

---

## 2. Completed Milestones & Strengths

1. **Trust features with honest evaluation**
   * Four trust scores (`Direct_Trust`, `Energy_Trust`, `Control_Trust`, `Composite_Trust`).
   * **Synthetic data:** Grayhole recall rises from **98.05% to 99.38%** (25 → 8 missed of 1,280, −68%). The gain holds in all 50 repeated CV folds (corrected t-test p ≈ 1e-8; McNemar p = 1.95e-4).
   * **Ablation:** one drop-ratio feature performs as well as all four trust scores (`pipeline/03`).
2. **Real-data validation on WSN-DS** (`pipeline/05`; `data/WSN-DS.csv`)
   * Grayhole recall 97.2–98.5%, in line with published work (GXGBoost 98.9%).
   * Trust features significantly help Logistic Regression (+8 pts on cluster heads) but not tree ensembles, boosting or MLPs.
   * **New finding:** among cluster heads, normal false alarms are 4.77% vs 0.15% on the full dataset (≈ 33×).
3. **Detectability floor** (`pipeline/04`)
   * Single-window detectors miss Grayhole nodes dropping less than about 25%.
   * Even the best possible single-window rule catches only 1.3% of 15% droppers at 1% false alarms.
4. **AT-TERF calibrated trust-deviation monitor** (`model_training/AT-TERF/trust_deviation.py`, `pipeline/06`, `07`)
   * Catches 95% of 15% droppers within 10 windows at about 1% false alarms (original: 0%; CUSUM baseline: 82%).
   * On/off + interference stress test: isolation recall 67% → 92%, honest-node FPR 0.04%.
   * Regression-checked against the existing tests; 8 new assertion tests.
5. **Literature grounding:** 33 references, verified against the papers or bibliographic indexes, in `terf_presentation/paper/references_verified.md`.
   * Earlier unverifiable claims were removed from the docs. Examples: the "theorem" attributed to Govindan & Mohapatra, the quote attributed to Almomani et al., and TEAD "superiority".
   * TEAD's datasets are now verified: NSL-KDD and CIC-IDS-2017.
6. **Interactive console:** cluster monitoring, distributions, forensic log, exports, and a **sandbox with live TERF inference** (`/api/predict`, parity-checked against Python). The live stream is still illustrative. *(The "severity levels 1–10" slider mentioned in older notes no longer exists.)*

---

## 3. Follow-Up Moves

### Move 1: Real-Time Model Inference Integration ✅ (sandbox) / ⬜ (live stream)
- [x] `/api/predict` POST endpoint in `frontend/server.py`
- [x] Load `results/terf_model.joblib` at server startup (start the server with `.venv/bin/python`)
- [x] Sandbox sends feature vectors via `fetch()`; shows real class probabilities and latency; labelled rule-based fallback when the model is unavailable
- [ ] Drive the **live stream** panel from the model (semester 8)
- [ ] Pin `scikit-learn==1.7.2` in `requirements.txt` (the saved models were pickled with 1.7.2; 1.9.1 loads them with a warning)

### Move 2: Official Kaggle WSN-DS Benchmark Validation ✅
- [x] `WSN-DS.csv` placed in `data/` (do **not** commit it, 26 MB)
- [x] Evaluated with `pipeline/05_model_family_baselines.py` (`pipeline/02` cannot read WSN-DS columns)
- [x] Side-by-side synthetic vs WSN-DS results and a verified literature comparison (`README.md` §7, paper Tables 2–4)
- [ ] Per-node temporal validation on real traces: not possible with WSN-DS (no run IDs). Needs NS-3/Cooja traces (Q2 path)

### Move 3: Edge & Embedded Deployment Feasibility ◐
- [x] Deployment topology stated: motes count packets; detection runs on the cluster head or gateway (paper §5, slides)
- [x] Cost of the temporal monitor measured: 160 bytes per node, ~3.5 µs per update
- [ ] Export decision trees to C (`m2cgen`/`emlearn`) and measure flash/RAM on a Raspberry Pi or ESP32 (semester 8)

### Move 4: Academic Formalities & Presentation ◐
- [x] **Defense deck:** `terf_presentation/Intelligent_Anomaly_Detection_System_for_Sensor_Networks.pptx` (36 slides, speaker notes on every slide)
- [x] **Paper draft (Springer Nature template):** `terf_presentation/paper/main.pdf`, compiled locally with TeX Live in `~/Storage/texlive`
- [x] **Study plan & viva prep:** `terf_presentation/Study_Plan.md`, `TERF_Supporting_Material.md`
- [ ] **Rewrite the paper in our own words** (sections assigned in `Study_Plan.md` §10), then run the university's Turnitin
- [ ] Author names, affiliations, declarations (including the AI-use statement); confirm the 6 `% CHECK` references
- [ ] Formal project report / thesis document if the department requires one separately
- [ ] Backup demo video (screenshots already in `terf_presentation/sandbox_demo/`)

---

## 4. Priority Roadmap

| Phase | Task | Priority | Status |
| :---: | :--- | :---: | :---: |
| Now | Team studies modules 1–7 (`Study_Plan.md`) | **Critical** | ⬜ Pending |
| Now | Rewrite paper in own words; Turnitin; author/declaration details | **Critical** | ⬜ Pending |
| Now | Choose a Q3 journal (check SJR) and submit | **High** | ⬜ Pending |
| Done | `/api/predict` sandbox inference | Critical | ✅ Done |
| Done | Viva defense deck | High | ✅ Done |
| Done | WSN-DS validation | Medium | ✅ Done |
| Sem. 8 | Live stream + AT-TERF API in the console; SHAP explanations | Medium | ⬜ Pending |
| Sem. 8 | Simulated neighbour reports so isolation runs end to end | Medium | ⬜ Pending |
| Sem. 8 | TinyML export (`m2cgen`/`emlearn`) and on-device measurement | Bonus | ⬜ Pending |
| Q2 path | NS-3/Cooja per-node traces, LSTM baseline, adaptive attackers, hybrid classifier + CUSUM | Bonus | ⬜ Pending |
| Any time | Backup demo video | Medium | ⬜ Pending |
| Done | Read and cite the 2026 *Sensors* PhyProvTrust-WSN paper (read in full; low overlap) | Medium | ✅ Done |
| Now | Update the public fork `arshad234567/Anomaly-Detection-…` after merging (it still shows the old 97.58% claims) | **High** | ⬜ Pending |

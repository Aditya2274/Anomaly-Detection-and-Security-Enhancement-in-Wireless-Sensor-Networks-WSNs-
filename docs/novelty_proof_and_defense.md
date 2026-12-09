# Novelty Proof and Academic Validation: TERF for WSN Intrusion Detection

1. [ ] This document provides formal mathematical, empirical, algorithmic, and academic validation for the **Trust-Enhanced Random Forest (TERF)** framework. All experiments use **synthetic data** from our own WSN-DS-style simulator (`pipeline/01_simulate_wsn_traffic.py`); the official WSN-DS records are not used. Numbers in this document come from the committed result files (`results/cyberattack_*.csv`, `results/robustness_report.txt`).

---

## 1. System Context: Threat Taxonomy, WSN Paradigm, and the "Insider Threat" Model

### 1.1 Threat Paradigm & Domain Definition

The TERF architecture is designed specifically for **Wireless Sensor Network (WSN) & IoT Protocol Security**, focusing on the detection of **Routing-Layer and MAC-Layer Insider Denial-of-Service (DoS) attacks**.

Unlike traditional IT endpoint security (which focuses on human-targeted phishing, executable payloads, and general-purpose OS malware), this framework protects **resource-constrained embedded sensor nodes** from **protocol-level routing disruptions and resource exhaustion attacks**.

---

### 1.2 Domain Comparison: Traditional IT vs. WSN/IoT Protocol Security

| Dimension                  | Traditional IT / Endpoint Security                              | Our Domain: WSN & IoT Security (TERF)                                                           |
| :------------------------- | :-------------------------------------------------------------- | :---------------------------------------------------------------------------------------------- |
| **Target Devices**   | Laptops, Servers, Smartphones (Windows, Linux, macOS)           | Microcontrollers, Battery-powered sensor nodes, IoT motes (e.g., CC2650, MicaZ)                 |
| **Common Attacks**   | Phishing, Ransomware, Trojan Binaries, SQLi, XSS                | **Blackhole, Grayhole, Flooding, Scheduling / Collision**                                 |
| **Target Layer**     | Application Layer & User Space (Human psychology, OS files)     | **Network Layer & Data Link / MAC Layer** (Radio & Routing Protocols)                     |
| **Attack Objective** | Steal credentials, encrypt disks, exfiltrate private files      | **Disrupt multi-hop routing, drop telemetry data, exhaust sensor batteries**              |
| **Device Resources** | Gigabytes of RAM, high GHz multi-core CPUs, constant wall power | Tiny memory (8–64 KB RAM), MHz microcontrollers, strictly finite battery capacity (e.g., 2.0J) |

Sensor nodes are headless, low-power embedded devices running routing protocols like **LEACH (Low-Energy Adaptive Clustering Hierarchy)**. They do not run web browsers, download `.exe` binaries, or have human operators reading emails—so phishing, malware binaries, and ransomware do not exist in this environment.

---

### 1.3 The Exact Taxonomy of Our 4 Attacks

In international cybersecurity taxonomies (ISO/OSI reference model and IEEE 802.15.4 WSN standards), the attacks in the **WSN-DS benchmark** fall into three specific protocol-layer categories:

```mermaid
flowchart TD
    A["WSN Protocol & Behavioral Attacks (WSN-DS Benchmark)"]
    A --> B["1. Routing & Forwarding Attacks<br/>(Network Layer)"]
    A --> C["2. Resource Exhaustion / DoS Attacks<br/>(Network / Transport Layer)"]
    A --> D["3. Medium Access Desynchronization<br/>(MAC / Link Layer)"]
  
    B --> B1["Blackhole Attack: 100% Packet Drop (Sinkhole)"]
    B --> B2["Grayhole Attack: Selective Forwarding (Stealth Drop)"]
    C --> C1["Flooding Attack: Broadcast Storm & Battery Exhaustion"]
    D --> D1["Scheduling Attack: TDMA Time-Slot Collisions"]
```

#### A. Routing & Selective Forwarding Attacks *(Network Layer)*

* **Blackhole Attack:** A compromised node advertises optimal zero-cost routing, attracts traffic from neighbor nodes, and **silently deletes 100% of transit data packets** (`DATA_F = 0`).
* **Grayhole Attack (Selective Forwarding):** An intelligent, stealthy attacker drops only **30%–60% of transit packets** to disrupt critical telemetry while evading naive threshold detectors by masquerading as natural wireless channel noise.

#### B. Resource Exhaustion / "Sleep Deprivation" DoS *(Network / Transport Layer)*

* **Flooding Attack:** During cluster setup, the attacker broadcasts massive bursts of fake Advertisement (`ADV`) and Join (`JOIN`) control packets. This overflows neighbor memory buffers and prevents sensor radios from entering low-power sleep mode, rapidly depleting their finite battery power.

#### C. Channel Contention & Desynchronization *(MAC / Data Link Layer)*

* **Scheduling Attack:** Under TDMA (Time-Division Multiple Access), each node is allocated a distinct time slot to transmit without interference. The attacker deliberately transmits out-of-slot, inducing frame collisions, transmission retries, and schedule breakdown.

---

### 1.4 Understanding "The Insider Threat"

#### Conceptual Model: Perimeter Authentication vs. Behavioral Integrity

To illustrate the architectural boundary between perimeter defense and behavioral detection:

* **Perimeter Defense (Outsider Threat Model):** Focuses on unauthorized entities attempting unauthorized ingress across the network boundary. This is mitigated through **Cryptographic Key Exchange, Shared Secrets, and Authentication Handshakes (e.g., AES-128 / TLS)**.
* **Behavioral Detection (Insider Threat Model):** Focuses on an authenticated entity that **already possesses valid cryptographic keys** and legitimate network membership, but deliberately misbehaves (e.g., dropping transit packets or generating malicious broadcast floods). Because authentication only validates identity rather than runtime execution integrity, behavioral trust monitoring is required.

#### Technical Reality: How an Authorized Sensor Node Gets Corrupted

Because sensor networks are deployed outdoors in unattended, physically accessible environments (forests, agricultural fields, bridges, military battlefields), nodes become compromised through three technical vectors:

1. **Physical Node Capture & Memory Extraction (JTAG/UART):**
   * Low-cost sensor nodes lack expensive Hardware Security Modules (HSM) or tamper-resistant silicon.
   * An adversary physically retrieves a node, connects to its hardware debug interfaces (**JTAG, UART, or SPI pins**), and reads the Flash/EEPROM memory.
   * The attacker extracts the network's **symmetric cryptographic keys (AES-128)**, injects malicious routing firmware, and returns the node to the field.
   * The node is now running malicious logic while holding 100% valid cryptographic credentials.
2. **Over-the-Air (OTA) Remote Firmware Exploitation:**
   * Sensor firmware is written in low-level C without virtual memory protection, ASLR, or stack canaries.
   * A vulnerability (such as a stack buffer overflow in packet parsing routines) allows an attacker within radio range to transmit shellcode that hijacks microcontroller execution over the air.
3. **Rogue Node / Sybil Cloning:**
   * Using cryptographic keys extracted from one compromised node, an attacker flashes the valid identity onto multiple unauthorized transceivers that join the network topology as legitimate members.

#### Domain Clarification: Why WSN Behavioral Detection Does Not Shift to Traditional IT / Endpoint Security

A critical domain distinction in our research is clarifying what "insider threat" and "behavioral detection" actually mean in low-power wireless sensor networks (WSNs) versus traditional enterprise IT.

Adopting this model **does not shift the problem to traditional IT/endpoint security** (like running EDR, OS hooks, or Sysmon agents), because the operational constraints and detection mechanisms in WSNs are fundamentally different.

Here is why the insider threat model is crucial for motes (CC2650, MicaZ) and how behavioral trust works without traditional endpoint tooling:

##### 1. What "Insider Threat" Means in IoT/WSNs

* In traditional IT, an "insider" is typically a rogue employee or an attacker who stole Active Directory credentials.
* In WSNs, an insider is a **physically captured or remotely exploited sensor node**:
  * **Physical Capture:** MicaZ and CC2650 nodes deployed in open/unattended fields lack hardware HSMs or tamper-resistant secure enclosures. An adversary can pick up a node, extract symmetric AES-128 keys via JTAG/bus snooping, and reprogram it.
  * **Firmware Exploits:** A buffer overflow in a lightweight network stack (e.g., Contiki-NG, TinyOS, FreeRTOS) can give an attacker control of the node over the air.
* Once compromised, this node holds valid cryptographic keys and passes all MAC-layer Message Integrity Code (MIC) and identity checks.
* Cryptographic authentication only answers: *"Is this packet from a legitimate member of the network?"*
* It cannot answer: *"Is this node acting in good faith according to the protocol rules?"*

##### 2. Why It Doesn't Shift to Traditional Endpoint Security

In traditional IT, behavioral detection relies on **endpoint telemetry** (HIDS/EDR running on the machine, inspecting process memory, kernel system calls, and file I/O).

On motes like **MicaZ** (8-bit ATmega128L, **4 KB RAM**) or **CC2650** (ARM Cortex-M3, **20 KB RAM**):

1. **Zero capacity for host monitoring:** There is simply no memory or CPU budget to run internal behavioral auditing or process monitors.
2. **The Byzantine reporter problem:** If the node's microcontroller is compromised, any self-reported telemetry is untrustworthy.

Instead of internal endpoint monitoring, WSN behavioral detection relies on **Cooperative, External Observation** via the shared wireless medium.

##### 3. How Behavioral Detection Actually Works in WSNs

Rather than monitoring the inside of the node, neighboring nodes monitor its **external radio behavior**:

| Detection Mechanism                              | How It Works on Motes                                                                                                                                                                                          |
| :----------------------------------------------- | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Watchdog / Promiscuous Overhearing**     | Node $A$ sends a packet to Node $B$ (intended next-hop). Because wireless is a broadcast medium, Node $A$ listens to confirm whether $B$ forwards the packet to Node $C$ within a short time window. |
| **Lightweight Trust & Reputation Metrics** | Each neighbor maintains a tiny counter array in RAM (e.g., packets forwarded vs. packets dropped, packet delivery ratio, delay).                                                                               |
| **Protocol Rule Compliance**               | Detects violations of protocol state machines (e.g., in RPL routing, does a neighbor suddenly broadcast an illegitimate `Rank = 1` claiming to be the sink?).                                                |

This requires no heavy endpoint agents, only standard radio operation and a few bytes of state per neighbor in the routing table.

##### 4. Attacks Only an Insider Threat Model Can Catch in IoT

Without behavioral trust, an authenticated captured node can cripple the network without breaking a single cryptographic primitive:

1. **Selective Forwarding / Grayhole Attacks:** The node forwards routing control packets (so it looks healthy in the topology) but silently drops sensitive sensor telemetry.
2. **Denial-of-Sleep / Energy Depletion:** The node continuously transmits non-standard preamble strobes or bogus requests, keeping neighbor nodes' radios awake and draining battery reserves in days instead of years.
3. **RPL Rank / Sinkhole Attacks:** The compromised node falsely advertises an optimal path to the 6LBR (Border Router), attracting transit traffic from half the network and then discarding it.

##### 5. Architectural Summary

* **It does not shift to endpoint security:** We are not monitoring internal OS state or process execution on the mote.
* **It is neighborhood-centric:** We are monitoring distributed network interactions (packet forwarding compliance, duty-cycle discipline, routing consistency) using promiscuous listening and lightweight reputation counters.
* **Why it is necessary:** Because in microcontrollers without tamper-proof silicon, cryptographic keys are easily extracted. Behavioral trust is the only safety net when cryptographic trust is breached.

---

### 1.5 Theoretical Limitation of Cryptographic Defenses

A foundational principle of WSN security is that:

> **"Cryptographic schemes guarantee Data in Transit (Confidentiality and Message Authentication), but have zero visibility into Node Internal Execution (Runtime Behavioral Integrity)."**

```mermaid
sequenceDiagram
    participant S as Sender Node (A)
    participant M as Compromised Insider Node (B)
    participant BS as Base Station (Sink)
    Note over S,M: Both nodes share valid AES-128 keys and certificates
    S->>M: 1. Sends Encrypted Packet [AES-128 + Valid MAC]
    Note over M: 2. Node B successfully decrypts packet with genuine key.<br/>Cryptographic check = PASS (100% Valid).
    Note over M: 3. Corrupted firmware deletes packet from RAM (DATA_F = 0).<br/>Does NOT transmit to Base Station!
    M--xBS: 4. Packet is silently dropped (never sent)
```

1. **The Cryptographic Pass:** When Node A sends an encrypted packet to Node B to forward to the Base Station, Node B possesses the valid cryptographic key. The packet decrypts, and the message authentication code (MAC) passes with 100% success.
2. **The Cryptographic Blind Spot:** Cryptography’s job ends the moment the packet is decrypted into Node B’s local RAM buffer. Encryption **cannot force the microcontroller CPU to execute the forwarding routine**.
3. If corrupted firmware simply deletes the packet from memory (`DATA_F = 0`) instead of putting it on the radio transmission queue, **encryption is completely blind to the fact that data was destroyed**.
4. To the cryptographic layer, every packet transmitted and acknowledged was perfectly legitimate.

---

### 1.6 How TERF Detects and Prevents the Insider Threat

Since cryptographic verification is blind to insider betrayal, **TERF monitors behavioral anomalies using multi-factor trust evaluation**:

```mermaid
flowchart LR
    A["Mutual Monitoring<br/>(Promiscuous Listening)"] --> B["Trust Quantification<br/>• Direct Trust: DATA_F / DATA_R<br/>• Control Trust: Quota Violations"]
    B --> C["Machine Learning (TERF)<br/>Classifies Blackhole, Grayhole, Flooding"]
    C --> D["Defense Policy<br/>Composite Trust < 0.40 ➜ Isolation Candidate<br/>(AT-TERF: 3-window confirmation + neighbour check)"]
```

1. **Promiscuous Neighborhood Monitoring:**
   Wireless is a broadcast medium. When Node A sends a packet to Node B to forward toward the Base Station, Node A’s radio remains in promiscuous receive mode for a designated window to verify whether Node B actually re-transmits the packet over the air.
2. **Dynamic Trust Quantification:**
   * **Direct Forwarding Trust:**

     $$
     \text{Direct Trust} = \frac{\text{DATA}_F}{\text{DATA}_R + \epsilon}
     $$

     If Node B receives 100 packets but forwards only 10 (Grayhole/Blackhole), Direct Trust collapses from `0.95` down to `0.10`.
   * **Control Broadcast Trust:**

     $$
     \text{Control Trust} = 1.0 - \left(\frac{\text{ADV + JOIN + SCH}}{\text{Total Packets}} \times 1.6\right)
     $$

     If Node B floods the channel with broadcast storm packets, Control Trust collapses to `0.08`.
   * **Composite Multi-Factor Fusion:**

     $$
     \text{Composite Trust} = 0.50 \times \text{Direct} + 0.30 \times \text{Control} + 0.20 \times \text{Energy}
     $$
3. **Automated Active Quarantine:**
   When Composite Trust falls below **0.40**, the static policy in `pipeline/01` labels the node **`ISOLATION_CANDIDATE`**. In the AT-TERF layer (`model_training/AT-TERF/`), isolation additionally requires 3 consecutive suspicious windows and neighbour agreement; rerouting around isolated nodes is described here as the intended response and is not simulated.

---

## 2. The Core Research Dilemma & Academic Novelty

### Why Blackhole, Flooding, and Scheduling Are Not the Novelty

* **Blackhole Attack:** Attacker drops **100% of received transit packets** (`DATA_F = 0`). Any naive threshold or simple decision tree achieves 100% precision and recall.
* **Flooding Attack:** Attacker broadcasts **150+ control packets** while normal nodes send 5. The packet count spikes dramatically; detecting it is mathematically trivial.
* **Scheduling Attack:** Attacker transmits outside assigned TDMA slots; its scheduling packet frequency is distinctly separated.

### The Real Open Challenge: Grayhole (Selective Forwarding)

In real-world Wireless Sensor Networks (WSNs), **legitimate, innocent nodes naturally experience 10%–20% packet drops** due to:

* Multipath fading and physical signal obstruction.
* Wireless packet collisions when multiple sensor nodes transmit simultaneously.
* Transient buffer queue overflow during high traffic.

An intelligent attacker exploits this by dropping only **30%–50% of packets** (Grayhole), purposefully mimicking bad wireless reception.

**The Machine Learning Dilemma:**
A standard model looking only at an instantaneous snapshot (`DATA_D = 35`) cannot determine:

* *Is this node experiencing temporary wireless interference?* OR
* *Is this node a malicious Grayhole attacker selectively dropping packets?*

A standard Random Forest misclassifies some of these ambiguous records as **Normal**, letting attacks succeed undetected (25 of 1,280 test Grayhole rows in our benchmark).

---

## 3. Empirical Proof: Exact Confusion Matrix Benchmark

Both **Standard Random Forest** and **Trust-Enhanced Random Forest (TERF)** were evaluated on the **exact same 16,000 held-out test records** (identical 80/20 stratified split, random seed 42):

### Standard Random Forest (15 Raw Features Only):

```text
               Blackhole  Flooding  Grayhole  Normal  Scheduling
Blackhole           1280         0         0       0           0
Flooding               0      1280         0       0           0
Grayhole               0         0      1255      25           0  <-- 25 ATTACKS MISSED
Normal                 0         0        56   11144           0
Scheduling             0         0         0       0         960
```

### Trust-Enhanced Random Forest (TERF - Proposed Approach):

```text
               Blackhole  Flooding  Grayhole  Normal  Scheduling
Blackhole           1280         0         0       0           0
Flooding               0      1280         0       0           0
Grayhole               0         0      1272       8           0  <-- 8 MISSED
Normal                 0         0        53   11147           0
Scheduling             0         0         0       0         960
```

### Summary of Empirical Evidence:

* **Total Grayhole Attack Test Records:** 1,280
* **Standard Random Forest Missed:** **25 attacks** (labeled as Normal traffic).
* **TERF Missed:** **8 attacks**.
* **Attacks Recovered by the Trust Features:** **17**.
* **Relative Reduction in Missed Attacks:** **68.0% fewer false negatives**.
* **Recall Improvement:** **98.05% $\rightarrow$ 99.38% (+1.33 pp)**. Grayhole precision is 95.73% (Std RF) vs 96.00% (TERF).

*The Standard RF matrix is reconstructed from `results/cyberattack_per_class_metrics.csv` (its recall and precision determine every cell). An earlier run quoted 31 → 8 (−74.2%); that run is not reproducible from the committed files.*

### Robustness: is the gain real? (`pipeline/03_robustness_eval.py`)

* **Repeated CV:** over 50 paired folds (5-fold × 10 repeats), TERF beats the Standard RF in **every fold** on accuracy (+0.11 pp), macro F1 (+0.16 pp) and Grayhole recall (+1.68 pp). Nadeau–Bengio corrected t-test p < 1e-5; McNemar on the seed-42 split p = 1.95e-4.
* **Trade-off:** Normal false-positive rate is slightly **higher** for TERF (0.42% vs 0.39%, p = 0.02).
* **Ablation:** a Random Forest given only one extra feature, `DATA_D / DATA_R`, matches TERF (no significant difference, corrected p > 0.3). The measurable benefit therefore comes from exposing a **forwarding ratio** to the trees; Energy, Control and Composite trust add nothing measurable on this dataset.

---

## 4. Algorithmic Proof: Random Forest Feature Importance

Random Forest calculates **Gini Feature Importance** (the total reduction in node impurity brought by each feature across all 60 decision trees). The table below is from the notebook model `model_training/results/terf_model.joblib`; the pipeline model `results/terf_model.joblib` gives the same ranking with trust features totalling 50.3%.

If trust scores were redundant, their importance would be negligible ($\approx 0.0$). Instead, the trees prioritized trust features above all raw packet counters:

|    Rank    | Feature Name                  | Gini Importance Weight | Type / Role                                                 |
| :---------: | :---------------------------- | :--------------------: | :---------------------------------------------------------- |
| **1** | **`Direct_Trust`**    |    **22.73%**    | **Novel Trust Feature** (#1 most predictive in model) |
| **2** | **`Composite_Trust`** |    **18.94%**    | **Novel Trust Feature** (#2 most predictive in model) |
|      3      | `DATA_D` (Dropped)          |         13.12%         | Raw packet count                                            |
|      4      | `SCH_S` (Schedule Sent)     |         10.13%         | Raw packet count                                            |
|      5      | `ADV_S` (Adv Sent)          |         7.37%         | Raw packet count                                            |
|      6      | `DATA_F` (Forwarded)        |         7.22%         | Raw packet count                                            |
| **7** | **`Control_Trust`**   |    **6.85%**    | **Novel Trust Feature**                               |
|      8      | `JOIN_S` (Join Sent)        |         5.68%         | Raw packet count                                            |
|      9      | `SCH_R` (Schedule Recv)     |         5.60%         | Raw packet count                                            |
|     10     | `DATA_R` (Data Recv)        |         1.19%         | Raw packet count                                            |

### Algorithmic Conclusion:

Together, `Direct_Trust`, `Composite_Trust`, and `Control_Trust` account for **48.52%** of total Gini importance, so the forest splits on trust scores more than on any raw counter.

**Caveats.** Gini importance shows which features the trees *used*, not that they are *necessary*: the trust scores are deterministic functions of the raw counters, and the ablation above shows a single drop-ratio feature performs as well. Gini importance is also biased toward continuous features such as these ratios. Finally, the simulator draws each class from mostly separate ranges, so a single rule (`Direct_Trust < 0.75`) already catches every Grayhole row at 0.84% Normal FPR.

---

## 5. Academic Literature Proof (Citations & Context)

### Paper 1: Almomani et al. (2016) — “WSN-DS: A Dataset for Intrusion Detection Systems in Wireless Sensor Networks”

* **Journal:** *Journal of Sensors* (Hindawi / Wiley) | **DOI:** [10.1155/2016/4731953](https://doi.org/10.1155/2016/4731953)
* **Official Publisher Link:** [https://www.hindawi.com/journals/js/2016/4731953/](https://www.hindawi.com/journals/js/2016/4731953/)
* **Official Kaggle Dataset Link:** [https://www.kaggle.com/datasets/bassamkasasbeh1/wsnds](https://www.kaggle.com/datasets/bassamkasasbeh1/wsnds)
* **What the paper did in short:** The authors built a dataset for WSN intrusion detection (WSN-DS, 374,661 records) by simulating sensor nodes running the LEACH routing protocol in NS-2, and trained an Artificial Neural Network (WEKA, holdout and 10-fold cross-validation) to classify four DoS attacks: Blackhole, Grayhole, Flooding and Scheduling.
* **The finding relevant to us:** per the paper's abstract, the ANN's classification accuracy was 92.8% (Blackhole), 99.4% (Flooding), 92.2% (Scheduling), **75.6% (Grayhole)** and 99.8% (Normal). Grayhole was the weakest class.
* **How we use it:** WSN-DS supplied our attack taxonomy and feature vocabulary and motivated our focus on Grayhole. Our 99.38% Grayhole recall is measured on **our synthetic data**, not on WSN-DS, so it is **not** directly comparable to 75.6%.

---

### Paper 2: Govindan & Mohapatra (2012) — “Trust Computations and Trust Dynamics in Mobile Adhoc Networks: A Survey”

* **Journal:** *IEEE Communications Surveys & Tutorials*, vol. 14, no. 2, pp. 279–298 | **DOI (to confirm on IEEE Xplore):** [10.1109/SURV.2011.042711.00083](https://doi.org/10.1109/SURV.2011.042711.00083)
* **What the paper did in short:** A survey of trust computation in **mobile ad hoc networks (MANETs)**: how trust is computed, propagated, predicted and aggregated, how network dynamics affect trust, and how trust supports security services.
* **How we use it:** background for modelling trust as an observed, time-evolving quantity (e.g. a forwarding ratio smoothed over windows, as in AT-TERF). It is a survey of MANETs, not WSNs, and it does not prove a theorem about packet counters; we cite it only as general motivation.

---

### Paper 3: Anwer et al. (2025) — “TEAD: Trust-Enhanced Anomaly Detection Framework for WSNs”

* **Journal:** *Wireless Networks* (Springer Nature, Published 2025) | **DOI:** [10.1007/s11276-025-03987-3](https://doi.org/10.1007/s11276-025-03987-3)
* **Official Publisher Link:** [https://link.springer.com/article/10.1007/s11276-025-03987-3](https://link.springer.com/article/10.1007/s11276-025-03987-3)
* **Authors / venue:** R. W. Anwer, M. Abrar, A. Salam, F. Ullah. *Wireless Networks* 31(6):4179–4197, 2025.
* **What the paper did in short:** TEAD evaluates node trust and applies anomaly detection (statistical models, LSTMs and autoencoders) to low-trust nodes in IoT-enabled WSNs. It is evaluated on **NSL-KDD and CIC-IDS-2017** (not WSN-DS) and reports 96% accuracy with a 2% false-positive and 3% false-negative rate (verified from the full text).
* **How it relates to our work:** it shows that combining trust with ML is active research. Our design differs in using a lightweight Random Forest plus a rule-based temporal layer (AT-TERF) instead of sequence models.
* **What we do not claim:** TERF's 99.62% accuracy is on our synthetic data, so it cannot be compared with TEAD's reported accuracy. Our batch prediction time (0.0008 ms per row on a PC) suggests a gateway-class device is plausible, but we have not measured on-device latency or memory.

---

### Literature Validation Matrix

| Research Question / Evaluation Vector                     | Foundational Literature               | Scientific Justification                                                                                                                                                        |
| :-------------------------------------------------------- | :------------------------------------ | :------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| **Why Grayhole Detection is the Core Focus**        | **Almomani et al. (2016)**      | The WSN-DS paper's ANN reached 75.6% accuracy on Grayhole, its weakest class; this motivates our focus (our own results are on synthetic data and are not comparable). |
| **Motivation for Time-Evolving Trust**              | **Govindan & Mohapatra (2012)** | Survey of trust computation and dynamics in MANETs; general background for ratio-based, window-smoothed trust.                                                         |
| **Positioning vs. Recent Work (2025)**              | **Anwer et al. (2025)**         | Shows trust + ML is active research; we explore a lighter Random Forest + rule-based temporal layer. No accuracy comparison is claimed (different data).               |

---

## 6. Physical Mechanism (Illustrative Example)

*The reasoning below is an intuitive illustration, not a trace of what the trees compute. The concrete mechanism is simpler: an axis-aligned decision tree cannot split on a ratio of two features directly, so providing `DATA_F / DATA_R` explicitly makes selective dropping separable with one split (see the ablation in §3).*

```text
Scenario: A sensor node drops 35 out of 100 received packets.

Question for ML Model: Is this node malicious or innocent?

• Standard Random Forest (Instantaneous View):
  - Input: DATA_D = 35, DATA_F = 65
  - Model Reasoning: "Normal nodes also lose 30-35 packets during peak traffic collisions.
    I cannot definitively call this an attack, so I classify it as NORMAL."
  - Outcome: Attack succeeds undetected (False Negative).

• Trust-Enhanced Random Forest (TERF - Behavioral View):
  - Input: Direct_Trust = DATA_F / (DATA_R + eps) = 0.53
           Control_Trust = 0.91 (Normal quota)
           Composite_Trust = 0.50*(0.53) + 0.30*(0.91) + 0.20*(0.60) = 0.65 (Degraded)
  - Model Reasoning: "An innocent node suffering collisions sends retransmission and buffer
    control packets, altering its control ratio. This node has a healthy control quota but a
    chronically deficient forwarding ratio (0.53). This matches the Grayhole signature."
  - Outcome: Malicious node classified as GRAYHOLE and quarantined.
```

---

## 7. Technical Defense Synthesis & Evaluation FAQ

### 7.1 Methodological Differentiation from Conventional Ensembles

**Research Evaluation Question:** *"What constitutes the core algorithmic novelty of this architecture? Is Random Forest not an established classification technique?"*

**Technical Defense Synthesis:**

> *"While Random Forest is an established ensemble classifier, standard implementations operating strictly on raw packet counts fail when confronted with non-deterministic, stealthy attacks.*
>
> *Within WSN security literature (exemplified by the WSN-DS benchmark), detecting overt attacks such as Blackhole (100% packet drop) or Flooding (massive broadcast surges) is computationally trivial. The primary open academic challenge is **Grayhole (Selective Forwarding)**, where packet drop ratios (30%–50%) closely overlap with legitimate wireless multipath fading, queue overflows, and channel collisions.*
>
> *The fundamental contribution of the TERF architecture is the formal integration of **dynamic multi-factor node trust scores** (Direct Forwarding Trust, Control Quota Trust, and Energy Trust) directly into the classifier's feature space.*
>
> *This design is validated through three distinct pillars:*
>
> 1. * **Empirical Validation:** On an identical 16,000-record synthetic test partition, TERF reduced undetected Grayhole attacks from 25 to 8 (68% fewer false negatives), raising recall from 98.05% to 99.38%. Across 50 repeated CV folds the gain holds in every fold (corrected t-test p < 1e-5).*
> 2. * **Algorithmic Validation:** `Direct_Trust` and `Composite_Trust` are the top two features by Gini importance (41.67% combined). An ablation shows a single drop-ratio feature gives the same benefit, so the contribution is exposing forwarding ratios to the classifier.*
> 3. * **Deployment Outlook:** Batch prediction costs about 0.0008 ms per row on a PC. A Random Forest is a plausible fit for a cluster head or edge gateway, not the sensor mote itself; on-device latency and memory have not been measured yet."*

---

## 8. Real-Data Validation and Temporal Detection (Q3 revision)

### 8.1 WSN-DS: do trust features help on real NS-2 data?
Five model families, Raw vs +Ratio vs +Trust features, compared on identical CV folds (`pipeline/05`; `results/model_family_wsnds_*`):
* **Logistic Regression:** +8.0 pts Grayhole recall on WSN-DS cluster heads (corrected t-test p = 1.4e-8); its Normal false alarms fall from 21.5% to 9.4%.
* **Decision Tree, Random Forest, HistGradientBoosting, MLP:** no significant Grayhole gain (all within ±0.6 pts). The Decision Tree's macro-F1 even drops slightly (−0.29 pts, p = 0.009).
* **Conclusion:** trust features help simple detectors; flexible models learn the forwarding ratio themselves.

### 8.2 The cluster-head shortcut
Nearly all WSN-DS attack rows are cluster heads, while 97% of Normal rows are member nodes. For the same Random Forest:

| Evaluation | Normal FPR |
|---|---|
| Full dataset | 0.15% |
| Cluster heads only | **4.77%** (≈ 33×) |

Including `id` or keeping duplicates changes accuracy by ≤ 0.03 pts (`results/wsnds_protocol_check.txt`). Our Grayhole recall (97.2–98.5%) is in line with published work (GXGBoost 98.9%), not superior to it.

### 8.3 The single-window detectability floor
Every single-window detector misses Grayhole nodes that drop less than about 25% of packets. **This is not an artefact of the training range:** the best possible single-window rule (a drop-ratio threshold at 1% false alarms) detects only **1.3%** of 15% droppers and 12.4% of 20% droppers (`pipeline/04`).

### 8.4 AT-TERF with a calibrated trust-deviation monitor
* **Why the original failed:** the original suspicion score followed P(attack), which is ≈ 0 for low-rate droppers.
* **The fix** (`model_training/AT-TERF/trust_deviation.py`): a z-test on the node's mean Direct Trust over its last 20 windows, calibrated on honest nodes only for 1% node-level false alarms.

| Synthetic temporal data | Detection |
|---|---|
| 15% droppers within 10 windows | **95.4%** (FPR 0.65%); original engine: 0% |
| 12% droppers within 30 windows | **98.8%** |
| Calibrated **CUSUM** baseline, 15% droppers within 10 windows | 82.4% |

Under on/off attackers with interference (`pipeline/07`), isolation recall rises from 67% to 92%, and honest-node record FPR stays at 0.04%. CUSUM alone flags fewer honest nodes (2 vs 13 of 360) but is slower (median delay 4 vs 2 windows) and cannot name the attack type.

**Closest prior work:** Cho & Qu (Sensors 2023) model consecutive packet drops. Our monitor differs: it tests windowed mean trust against an honest baseline, with a threshold calibrated to a target false-alarm rate, and is combined with a classifier-driven state machine.

**Limitations:**
* the temporal results are on simulated data, because WSN-DS merges runs without a run ID;
* adaptive attackers that stay below the threshold (about 10–12% sustained drop) remain future work.


---

## 9. Novelty Assessment (literature check, Dec 2026)

This project is best presented as an **empirical study**. The building blocks (trust ratios, Random Forests, sequential tests) are established; the contributions are what the experiments show.

| Contribution | Closest prior work | Honest novelty |
|---|---|---|
| Cluster-head evaluation of WSN-DS (normal FPR 0.15% → 4.77%) | None found among the published WSN-DS studies we reviewed (all report full-dataset metrics) | **Strongest.** Claim it "to our knowledge" |
| Trust features across 5 model families with corrected significance tests | Trust + ML is common (e.g. TEAD 2025); PhyProvTrust-WSN (Abouelkheir, *Sensors* 2026) adds provenance + trust to an RF IDS on WSN-DS (recall 97.1→97.4%), but for explainability, with no classifier-family or cluster-head analysis | **Low** for the idea, **moderate** for the controlled negative result |
| Single-window detectability floor (~25%, best-rule bound) | Channel-aware detection (Shila, Cheng & Anjali, IEEE TWC 2010) already notes loss-rate detectors fail when the drop rate ≈ channel error | **Low–moderate.** We quantify a known difficulty |
| AT-TERF calibrated trust-deviation monitor | SPRT for selective forwarding (Brown & Du, IEEE ICC 2008); consecutive-drop trust (Cho & Qu, Sensors 2023); CUSUM | **Low–moderate.** The new part is the calibrated combination with a classifier and the measured trade-offs |

**Wording rule:**
- never claim "first" or "novel" for trust features, the floor or the temporal monitor;
- lead with the cluster-head finding;
- earlier sections of this document that call the trust scores "the core novelty" should be read in that light.

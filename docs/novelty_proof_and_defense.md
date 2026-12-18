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

* **Scheduling Attack:** Under TDMA (Time-Division Multiple Access), each node is allocated a distinct time slot to transmit without interference. In WSN-DS (Almomani et al., 2016) the attacker is a malicious cluster head that, during LEACH setup, **assigns the same TDMA slot to every member node**, so their transmissions collide and packets are lost. (Quote this version in a viva: it is the one the dataset implements.)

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

**Which number to quote.** The three cluster-head figures come from the same data under different fold setups, and they agree:
- **4.77%:** one 5-fold run, seed 0 (`results/wsnds_protocol_check.txt`, protocol D).
- **4.90 ± 0.47%:** 10 folds, row split (`pipeline/05`).
- **5.01 ± 1.54%:** 10 folds, node-grouped (`pipeline/05 --split node`).

For the journal, quote **4.90 ± 0.47% (10 folds) vs 0.15 ± 0.02% (all rows, 5 folds)** (≈ 33×, Random Forest, Raw features) as the headline, and give 4.77% and the node-grouped 5.01% as robustness checks. Use the same pair everywhere: abstract, results, slides.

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

**Closest prior work:** sequential tests on forwarding behaviour: SPRT for selective forwarding (Brown & Du, IEEE ICC 2008) and CUSUM (Page, *Biometrika* 1954). Cho & Qu (Sensors 2023) model consecutive packet drops instead. Our monitor is a windowed-mean test from the same family as SPRT and CUSUM, so the test itself is not new. Calibrating the threshold on honest nodes is not a difference either: our CUSUM baseline is calibrated the same way, and SPRT fixes its error rates by design. What is new is combining the monitor with the classifier (score = max(classifier suspicion, deviation), fed to the state machine) and measuring the trade-offs against a calibrated CUSUM baseline.

**Limitations:**
* the temporal results are on simulated data, because WSN-DS merges runs without a run ID;
* adaptive attackers that stay below the threshold (about 10–12% sustained drop) remain future work.

### 8.5 Benchmark audits: node-grouped validation and WSN-BFSF (Dec 2026)
**Why.** The guide asked for a more recent dataset than WSN-DS (2016). Random row splits also put the same sensor in both training and test. A reviewer can ask whether the models recognise nodes rather than behaviour.

**WSN-DS under node-grouped CV** (`pipeline/05 --split node`, grouping on `id % 1000`, 2 × 5 folds). For Random Forest, Decision Tree, Logistic Regression and HistGradientBoosting every metric stays within 0.65 pts of the row split (largest per family: RF 0.33, DT 0.43, LR 0.46, HGB 0.65). The MLP varies most, up to 2.8 pts Grayhole recall on cluster heads. Random Forest, Raw features:
- Grayhole recall: 97.12 → 97.07% (full) and 97.86 → 97.78% (cluster heads).
- Normal FPR: 0.15 → 0.15% (full) and 4.90 → 5.01% (cluster heads).

Full table with mean ± sd: `results/benchmark_audit_table.md` (`pipeline/11`).

So the cluster-head shortcut (§8.2) is not a node-identity artefact. In WSN-DS, attacks follow the rotating cluster-head role, and every node number 0–99 is an attacker in some rounds. Logistic Regression's trust gain holds (+5.5 pts Grayhole recall, p = 2.7e-5). For tree models the gains are +0.2–0.4 pts with p-values either side of 0.05 depending on the split (RF +Ratio vs Raw: 0.021 row, 0.071 node), so **no significance is claimed for them**.

**WSN-BFSF (2023)** (Dener, Okur et al., *IEEE IoT J.* 11(2), 2024; `pipeline/10`, 2 × 5 folds per split):
- **Labels encode identity.** Blackhole and Forwarding labels cover every row of 8 and 5 fixed attacker nodes. Flooding covers rows whose source is node 18. A lookup on these IDs scores 99.16%.
- **Results depend on node identity.** With all 17 columns on the row split (the published protocol), Random Forest reaches 99.92%. Removing the six identity columns (`S_Node`, `Node_id`, `Src_Node_ID`, `Dest_Node_Num`, `Source_IP_Port`, `Des_IP_Port`) drops Blackhole recall to 0.9% and Forwarding recall to 11.1% on the row split, and to 0.4% and 4.6% on the node split. Macro F1 falls from 99.6 to about 50–54. Flooding stays detectable from behaviour (about 99.6%).
- **TERF's features cannot be computed.** Event codes are 1 / 2 / 4, inferred to mean send / receive / forward because the dataset is undocumented. There are no drop events and no receive events for data packets.

**Use in the paper.** Present both as benchmark audits next to the cluster-head finding, under one theme: *WSN intrusion benchmarks overstate detection unless evaluation controls for role and identity.*


---

## 9. Novelty Assessment (literature check, Dec 2026)

This project is best presented as an **empirical study**. The building blocks (trust ratios, Random Forests, sequential tests) are established; the contributions are what the experiments show.

| Contribution | Closest prior work | Honest novelty |
|---|---|---|
| Cluster-head evaluation of WSN-DS (normal FPR 0.15% → 4.77%; holds under node-grouped CV, §8.5) | None found among the published WSN-DS studies we reviewed (all report full-dataset metrics) | **Strongest.** Claim it "to our knowledge" |
| WSN-BFSF identity audit (99.92% → Blackhole/Forwarding recall 0.9%/11.1% without node IDs, §8.5) | None of the 14 WSN-BFSF studies we reviewed (2024–2026, §9.1) evaluates on unseen nodes. All use random or stratified row splits. At least 6 keep the identity columns, and 3 rank them among the top features. The one dataset-quality study (Ismail et al., ICMI 2024) removed the node ID from WSN-DS but kept WSN-BFSF's | **Moderate; the second-strongest claim.** Claim it "among the studies we reviewed" / "to our knowledge" |
| Trust features across 5 model families with corrected significance tests | Trust + ML is common (e.g. TEAD 2025); PhyProvTrust-WSN (Abouelkheir, *Sensors* 2026) adds provenance + trust to an RF IDS on WSN-DS (recall 97.1→97.4%), but for explainability, with no classifier-family or cluster-head analysis | **Low** for the idea, **moderate** for the controlled negative result |
| Single-window detectability floor (~25%, best-rule bound) | Channel-aware detection (Shila, Cheng & Anjali, IEEE TWC 2010) already notes loss-rate detectors fail when the drop rate ≈ channel error | **Low–moderate.** We quantify a known difficulty |
| AT-TERF calibrated trust-deviation monitor | SPRT for selective forwarding (Brown & Du, IEEE ICC 2008); consecutive-drop trust (Cho & Qu, Sensors 2023); CUSUM (Page, Biometrika 1954) | **Low–moderate.** The new part is the calibrated combination with a classifier and the measured trade-offs |

**Wording rule:**
- never claim "first" or "novel" for trust features, the floor or the temporal monitor;
- lead with the cluster-head finding, with the WSN-BFSF audit as its companion;
- call WSN-BFSF "a more recent benchmark", never "real-world data" (it is NS-2 simulation too);
- earlier sections of this document that call the trust scores "the core novelty" should be read in that light;
- do not claim to be the *first* to try node-grouped CV on WSN-DS. FedSHAP-WSN (Sharmila & Deepanramkumar, *Array* 31:101114, 2026) describes an "identity-grouped" WSN-DS split. Its public code (github.com/Deepan777/FedSHAP-WSN, `notebooks/NB1_Setup_Data.ipynb`, checked 19 Dec 2026) does not actually group by node:
  - it searches for a column named `'id'`, but WSN-DS's column is `' id'` with a leading space, so it prints "No explicit node ID column found";
  - it then hashes `Is_CH, who CH, Dist_To_CH, SCH_S, SCH_R, dist_CH_To_BS` into **245,656 pseudo-node groups for 374,661 rows**, which is close to a row-level split;
  - the `id`, `Time` and `who CH` columns stay in its 18 input features.

  Our split groups on the real sensor number (`id % 1000`, 100 nodes);
- cite WSN-BFSF as "obtained from the authors' Kaggle upload (kaggle.com/datasets/celilokur/wsnbfsfdataset; listed authors Dener, Okur, Al, Orman; checked 19 Dec 2026)". The Cybersecurity Dataset Observatory (Cerasuolo et al., arXiv 2611.20812, Table 21, checked 9 Nov 2026) lists WSN-BFSF as "Data not published; no official download location was found", and the dataset has no documentation (Event codes 1/2/4 are inferred).

### 9.1 WSN-BFSF literature review (Dec 2026)
We screened all ~70 papers that cite WSN-BFSF on Google Scholar (19 Dec 2026). Fourteen of them run experiments on it:

| Study | Split | Identity columns | Reported result | Read |
|---|---|---|---|---|
| Ismail, Dawoud & Reza, IEEE ICMI 2024 (doi 10.1109/ICMI60790.2024.10586154) | 80/20 | **Kept.** Removes `Node id` from WSN-DS but only `Trace_Level` and `Des_IP_Port` from WSN-BFSF. Its RFE ranks `Node_id`, `Dest_Node_Num` and `Src_Node_ID` first | LightGBM 99.9%; 100% with 14 features | full |
| Nguyen, Vo & Yoo, *Sensors* 24:3339, 2024 (GSWO-CatBoost) | random 80/20 | **Kept.** The selected 5-feature subset includes index 3 = `Node_id` (our mapping from the published column order) | 99.99% | full |
| Soni, Kukreja & Malhotra, *SN Comput. Sci.* 5:1105, 2024 | 80/20 | 16 features "as prescribed", none named as removed | 99.9% (SMOTE) | full |
| Al Sukkar & Al-Sharaeh, *ETASR* 15(1), 2025 (doi 10.48084/etasr.7191) | random, after downsampling | **Kept.** LIME ranks `Dest_Node_Num` top for Forwarding; `Node_id` and `S_Node` lead for Normal | 100% (soft ensemble) | full |
| Devi, Nandal & Sehrawat, *IJIT* 17:951, 2025 | "separate validation set" | not stated | 94% | full |
| Mohan & Arumugam, ICIDA 2025, LNNS 2007, 2026 | 80/20 + SMOTETomek | not stated | RF 99.96% | abstract |
| Baniata et al., *Future Internet* 18(3):119, 2026 | stratified 80/20 | χ² keeps 16 of 17; the dropped one isn't named | 99.37% | full |
| Abouelkheir, *Sensors* 26(18):5695, 2026 | fixed partition | not stated | 99.3% | full |
| Sharma, Rani & Shabaz, *Sci Rep* 2026 (GRU-LSTM) | split + k-fold | **Kept** (all 18 listed) | 98.74% | full |
| Ahmad, *Appl. Comput. Inform.* 2026 (doi 10.1108/ACI-06-2026-0474) | 5-fold random CV | **Kept.** Removes record IDs from WSN-DS but uses all 17 WSN-BFSF columns | 99.0–99.2% | full |
| Sankeawthong et al., *Computer Networks* 286:112430, 2026 (TrustFed-IDS) | Dirichlet label-skew clients (α = 0.5), not per node | **Kept** ("all original features are retained") | 96.1%; Forwarding F1 0.59–0.61, Blackhole F1 0.27 | full |
| Sankeawthong et al., MobiSys Workshops 2026 (SecureNet) | k-fold | not stated | up to 99.98% | abstract |
| Jabez et al., *IJCNIS* 18(2), 2026 (doi 10.5815/ijcnis.2026.02.12) | 80/20 rows | none named as removed | 99.2% | full |
| Sinha et al., *Procedia CS* 283:2597, 2026 | 70/30 of the full dataset | none named as removed | DT 97.5% | full |

**Excluded:** they only cite WSN-BFSF, or use other data:
- Pitta et al. 2026 (WSN-DS)
- ChainShieldML (*Sci Rep* 2025)
- Dwivedi et al. (*Sci Rep* 2026)
- SC-MLIDS (TON_IoT)
- Fares et al. 2025
- PSO_KAN 2025
- DNN-KAN (*IEEE Access* 2025, merged WSN-DS)

Rani & Bhasin (JIDMIS 2026) is a review that lists datasets we could not trace to any real source, so do not cite it.

**Context citations for shortcut learning in IDS:**
- Kostas, Just & Lones, *IEEE Networking Letters* 7(1), 2025 (identity features fail on isolated sessions)
- Roy & Minu, arXiv 2609.28725, 2026 (random splits inflate IoT IDS recall)
- Arp et al., USENIX Security 2022 ("Dos and Don'ts")
- Engelen et al., IEEE S&P Workshops 2021 (CICIDS2017 audit)

Check the last two in Google Scholar before citing them.

**Paper wording:**
> *In the 14 WSN-BFSF studies we reviewed (2024–2026), all evaluate on random row splits and none tests on unseen nodes. Even a dataset-quality comparison that removed the node identifier from WSN-DS kept WSN-BFSF's identity columns, which its own feature ranking placed first (Ismail et al., 2024). Under node-grouped evaluation without these columns, Blackhole and Forwarding recall falls to 0.4% and 4.6% (§8.5).*

**Supporting observation (word it as "consistent with", not proof):** TrustFed-IDS normalises the features, and its neural network cannot look up node IDs exactly the way a tree can. Its Blackhole and Forwarding F1 on WSN-BFSF are low (0.27 and about 0.6), which fits our finding that these classes carry little behavioural signal.

---

## 10. Points Clarified in the Dec 2026 Review

### 10.1 Name: AT-TERF
* **TERF** = Trust-Enhanced Random Forest.
* **AT-TERF** = **Adaptive Temporal** TERF. *The code never spells out "AT"; this expansion follows from the docs ("Adaptive AT-TERF policy", "AT-TERF temporal layer"). Confirm it as a team and use it consistently on slides and in the paper.*
* TERF judges one window at a time. AT-TERF remembers each node's history (EWMA trust, deviation monitor, state machine) and decides over many windows.

### 10.2 What "window" means (three uses)
1. **Observation period (a row):** one node observed for a fixed period, roughly one LEACH round. In `pipeline/01` the `Window` column is 1–10 (360 s each); in the sequence simulators it is 1–100 (v1) or 1–150 (v2).
2. **Rolling window:** `TrustDeviationMonitor(window=20)` keeps each node's last 20 Direct Trust values; `min_windows=3` keeps the score at 0 until a node has 3 windows of history.
3. **Confirmation windows:** `SecurityDecisionEngine(confirmation_windows=3)` needs 3 consecutive suspicious windows before `ISOLATION_CANDIDATE`; one normal window resets the count.

### 10.3 Statistical tests and significance level
* **Main test:** Nadeau–Bengio (2003) corrected resampled t-test, paired and two-sided, over 50 CV folds (5-fold × 10 repeats), df = 49. The extra $n_{test}/n_{train}$ variance term accounts for overlapping training sets.
* **Also used:** Wilcoxon signed-rank (paired folds) and exact McNemar (seed-42 split).
* **Significance level:** the code reports exact p-values and sets no threshold; read them against the conventional **α = 0.05**.
* **When the tests disagree:** TERF vs RF + DropRatio gives Wilcoxon p ≈ 0.001–0.003 but corrected t-test p > 0.3. Wilcoxon ignores fold overlap and is too optimistic here, so the corrected t-test is the result to report (no significant difference).
* **Report openly:** TERF's Normal FPR is significantly higher than Std RF's (p = 0.022), though only by ~0.03 pp.

### 10.4 Why keep trust features if they do not help strong classifiers
For RF, HGB and MLP they add nothing significant beyond a drop-ratio feature (§8.1, slide 23). They still earn their place because:
1. **They are the state AT-TERF tracks over time.** A bounded per-node score in [0, 1] is what the EWMA and the deviation monitor follow; that is what catches low-rate Grayhole nodes (§8.3–8.4).
2. **They help simple models:** +8 pp Grayhole recall for Logistic Regression on WSN-DS cluster heads (p = 1.4e-8). This matters where only a small model can run.
3. **They make alarms explainable:** "forwarding trust 0.61 vs normal 0.93" says what is wrong; raw counters do not.
4. **They are comparable across nodes**, so one honest-node baseline and one calibrated threshold serve every node.

*Open gap:* Direct Trust is essentially a normalized drop ratio. To show that tracking trust (not just the ratio) matters, compare a deviation monitor on `Drop_Ratio` with one on `Direct_Trust` in `pipeline/06`.

### 10.5 Hand-set constants: where they come from
| Constant | Formula | Status |
|---|---|---|
| 1.6 | Control Trust = 1 − 1.6 × control / total | Hand-chosen (initial pipeline, Nov 2026) |
| 0.50 / 0.30 / 0.20 | Composite Trust weights | Hand-chosen (initial pipeline) |
| α = 0.7 | H = 0.7·H_prev + 0.3·Composite | Hand-chosen (AT-TERF, Nov 2026) |
| 0.6 / 0.4 | S = 0.6·P(attack) + 0.4·(1 − H) | Hand-chosen (AT-TERF) |
| 0.50, 0.65, 3 windows; 3 reports, 67%, 5 windows | State thresholds, neighbour verification, recovery | Hand-chosen (AT-TERF) |
| z* (3.14 / 4.04), CUSUM k and h | Deviation monitor and CUSUM thresholds | **Calibrated** on honest nodes for 1% node-level FPR |

* **No code fits the hand-chosen values.** The reasoning below explains why they are sensible; it is a justification, not a derivation.
  * **1.6:** honest nodes send ~6% control traffic → Control Trust ≈ 0.90; flooding nodes in `pipeline/01` send ~57% → ≈ 0.09. Control Trust reaches 0 when control traffic is 62.5% (1/1.6) of all traffic.
  * **0.50 / 0.30 / 0.20:** forwarding behaviour is the most direct sign of Blackhole/Grayhole; control traffic covers Flooding/Scheduling; energy is the noisiest signal. The weights sum to 1, so the score stays in [0, 1].
  * **α = 0.7:** one noisy window cannot erase a good history, yet a real attack shows within a few windows.
* **Circularity risk:** the same team designed the simulators and the constants, so the constants may suit the synthetic data better than real data.
  * WSN-DS (NS-2, Almomani et al.) is an independent check: the same constants were applied unchanged.
  * The AT-TERF constants are tested only on our own simulators.
* **To do:** a sensitivity analysis that varies each constant by ±20–50% and reports recall and false alarms, mainly for the AT-TERF constants.

### 10.5a Honest-loss assumption: Beta(1.5, 20)
* **Where:** `pipeline/01_simulate_wsn_traffic.py` line 61 (copied into `pipeline/04` and `06`). Added in the first commit (2026-11-03) with only a code comment ("2% to 15% packet loss") as justification.
* **What it is:** each honest row draws its loss fraction from Beta(1.5, 20): mean 7%, median 5.7%, 95th percentile 17.6%, 99th percentile 24%. About 9% of honest rows lose 15% or more.
* **Why these numbers (reconstructed, not recorded):** mean = a/(a+b) = 7% fixes b ≈ 13.3a; a = 1.5 (just above 1) puts the most common value at a small loss (≈ 2.6%) instead of 0; small a and b keep the spread wide.
* **Not derived from data or a paper.** Supporting literature for the *range*, not the exact values:
  * Zhao & Govindan (SenSys 2003): indoors, "fully half of the links experienced more than 10% packet loss, and a third more than 30%". Our model is milder than that.
  * Srinivasan et al. (ACM TOSN 2010): real loss is bursty and temporally correlated; our windows are independent (a limitation).
  * Yu & Xiao (2006) evaluate at a 15% channel error rate; Ganeriwal et al. (2008) use Beta for forwarding reputation.
* **Sensitivity (`pipeline/09`, `results/noise_sensitivity_report.txt`):**

| Honest loss | Single-window rule: 50% point | 15% droppers caught after 10 windows (deviation / CUSUM) |
|---|---|---|
| Beta(1.5, 48.5), mean 3% | 11.2% | 100% / 100% |
| **Beta(1.5, 20), mean 7% (default)** | **24.4%** | **92.8% / 75.2%** |
| Beta(1.5, 10), mean 13% | 43.2% | 0% / 0% |
| Beta(6, 80), mean 7%, narrow | 14.8% | 100% / 100% |
| Beta(1, 13.3), mean 7%, wide | 29.3% | 65.8% / 26.2% |
| Beta(1.5, 6), mean 20% | 60.0% | 0% / 0% (90% detection needs a 39% dropper) |
| Beta(1.5, 3.5), mean 30% | 77.1% | 0% / 0% (90% detection needs a 57% dropper) |

  * **Not robust:** the absolute numbers ("floor ≈ 25%", "95% of 15% droppers") hold for the default model only.
  * **Why 3–30%:** it spans the link loss Zhao & Govindan measured on real motes, from benign outdoor to harsh indoor (a third of indoor links lost more than 30%). This grounds the *range tested*; it does not prove the default 7%.
  * **Robust in all seven settings:** the deviation monitor detects lower drop rates than the best single-window rule; it is at least as good as CUSUM; honest-node false alarms stay near 1% after recalibration.
  * The default row (92.8% / 75.2%) is an independent rerun of `pipeline/06` (95.4% / 82.4%): the difference is sampling variation.
* **Viva answer:** "Beta(1.5, 20) is a modelling assumption, not fitted to measured data. Measurements on real motes show honest link loss from a few percent to over 30%, so we tested 3–30%. The absolute detection limits move with the noise, which we report, but the temporal monitor beats single-window detection throughout."


### 10.6 Sequence simulators v1 and v2
Both produce per-node time series, which WSN-DS cannot (no run IDs).

| | v1 (`sequence_simulator.py`) | v2 (`sequence_simulator_v2.py`) |
|---|---|---|
| Size | 5 clusters × 10 nodes × 100 windows | 5 × 10 × 150 (plus a 60-cluster, 600-node run) |
| Attackers | Fixed: nodes 3/5/7/9 = Blackhole/Grayhole/Flooding/Scheduling | 4 random nodes per cluster, random attack type |
| Attack start | Fixed: windows 30/40/50/60 | Random, windows 20–90 |
| On/off attackers | No | Half alternate 8 windows on, 8 off |
| Normal loss | 2–15% | 2–18%, plus 7% interference windows at 20–55% |
| Blackhole / Grayhole drop | 92–100% / 28–62% | 65–98% / 25–75% |
| Flooding | 45–100 ADV | 5–35 extra ADV |

* **v1 is a sanity check** that the AT-TERF state machine fires correctly.
* **v2 is a stress test** (`pipeline/07`):
  * The deviation monitor raises isolation recall from 67% to 92%, with a median delay of 2 windows (CUSUM: 4).
  * It flags 13 of 360 honest nodes (CUSUM: 2).
* **v2 exposed weak transfer:** the classifier trained on cleaner data gets only 59.5% of v2 Blackhole and 14.6% of v2 Flooding right, because it learned its training simulator's ranges.
* **v2 has no low-rate attacker** (Grayhole ≥ 25%); the 15%-dropper results come from `pipeline/06`.
* Both simulators draw each window's traffic independently; only energy carries over between windows.

### 10.7 Why compare with CUSUM and not SPRT
* **Likely question:** "Brown & Du (2008) already detect selective forwarding with SPRT. Why didn't you compare with it?"
* **Answer:** "CUSUM is essentially a repeated SPRT that restarts whenever the evidence favours 'honest'. It is the standard way to run SPRT continuously on a stream, so our calibrated CUSUM baseline stands in for that family. The deviation monitor detects more 15% droppers than CUSUM (95.4% vs 82.4% within 10 windows) and isolates faster on v2 (median 2 vs 4 windows), but it flags more honest nodes on v2 (13 vs 2 of 360). We do not claim the test itself is new."
* **Follow-up: "z = 2.326 is a one-sided test at 1%. Why calibrate?"** The monitor re-tests every window on overlapping histories, so a node gets many chances to cross the threshold, and the node-level false-alarm rate would be well above 1%. `calibrate_z_threshold()` (`model_training/AT-TERF/trust_deviation.py`) picks the threshold so that at most 1% of honest nodes are ever flagged. This also covers correlation between consecutive windows, which the textbook z-test ignores.

### 10.8 Is AT-TERF a "window-based CUSUM"? (No: get the description right)
* **Common mix-up:** "AT-TERF is a CUSUM that forgets old windows and stores only the result." Two parts of that are wrong.
* **1. The deviation monitor is a sliding-window mean test, not a CUSUM.** Its textbook name is a moving-average test (a moving-average control chart), a sibling of CUSUM.

  | | CUSUM (`pipeline/cusum_baseline.py`) | Deviation monitor (`trust_deviation.py`) |
  |---|---|---|
  | Stores | **one number** per node: the running score | **the last 20 raw Direct Trust values** per node (`deque(maxlen=20)`) |
  | Each window | adds (μ₀ − trust − k), floored at 0 | drops the oldest value, adds the newest, recomputes the mean |
  | Forgetting | gradual: honest windows pull the score back to 0 | abrupt: window 21 is gone completely |
  | Decision | score ≥ h | one-sided z-test of the 20-window mean against honest nodes |

  So it is CUSUM that "stores only the result"; the monitor keeps the raw values.
* **2. AT-TERF is more than the monitor.** Each window:
  1. the TERF classifier gives a suspicion score (does this window look like an attack?);
  2. the deviation monitor gives a deviation score (has trust been low across recent windows?);
  3. `AdaptiveTrustEngine` takes **max(suspicion, deviation)** and also tracks EWMA historical trust (α = 0.7);
  4. `SecurityDecisionEngine` needs **3 consecutive** windows with score ≥ 0.50 for `ISOLATION_CANDIDATE`; one window below 0.50 resets the count.

  The classifier catches obvious attacks in a single window and names the type; the monitor catches slow droppers the classifier cannot see.
* **Viva answer:** "AT-TERF combines the per-window TERF classifier with a sliding-window trust test, a moving-average relative of CUSUM, and confirms over 3 windows before isolating a node. The test catches slow droppers the classifier misses; the classifier names the attack type."
* **If asked how it differs from CUSUM:** "CUSUM keeps one running score and forgets gradually; ours keeps the last 20 windows and drops anything older. In our experiments ours detects faster (95.4% vs 82.4% of 15% droppers within 10 windows; median isolation delay 2 vs 4 windows on v2) but flags more honest nodes on v2 (13 vs 2 of 360). Most of those 13 come from the classifier, not the monitor: the original AT-TERF without the monitor already flagged 10, so the monitor added 3. The comparison is full AT-TERF against CUSUM alone."

### 10.9 "Is your model overfitting?" and "Why not use the newest dataset?"
* **Overfitting: no.** On the synthetic data, TERF scores 99.86% on its training rows and 99.62% on unseen test rows, a gap of 0.24 pts (`results/terf_predictions_meta.json`). Across 50 CV folds the accuracy is 99.69 ± 0.04. An overfit model would show a large train–test gap and unstable folds.
* **The real risks are an easy dataset and shortcuts, and we test for both:**
  - The synthetic classes are separable by design (one `Direct_Trust < 0.75` rule catches every Grayhole row). That is why we validate on WSN-DS.
  - *Role shortcut:* WSN-DS attackers are almost all cluster heads. Testing on cluster heads only raises Normal FPR from 0.15% to about 5% (§8.2).
  - *Identity shortcut:* node-grouped CV changes WSN-DS results by at most 0.65 pts for four of five model families (the MLP, up to 2.8 pts), but it exposes WSN-BFSF, where accuracy comes from node IDs (§8.5).
* **Viva answer:** "Our model doesn't overfit: train and test differ by 0.24 points and CV variance is tiny. The bigger risk in this field is shortcut learning in the benchmarks. We checked two shortcuts: cluster-head role on WSN-DS and node identity on both datasets."
* **If asked why WSN-DS (2016) is still the main benchmark:** "We tried the most recent public WSN attack dataset, WSN-BFSF (2023). Its labels mark which node sent a row, so a node-ID lookup alone scores 99%. Without IDs, Blackhole and Forwarding detection falls to about 1–11%. It also has no packet-drop records, so trust features can't be computed. We report it as an audit and keep WSN-DS, validated with node-grouped CV, as the main real-data benchmark."

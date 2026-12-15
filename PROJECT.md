# Project 39 — IoT Infrastructure Monitoring Agent

> An agent that watches a **water network** and a **bridge** through IoT sensors, and answers four questions on its own:
> **Is something wrong? Where? How dangerous? Who goes, and when?**

| | |
|---|---|
| **Project** | #39 — Agent de surveillance d'infrastructures (IoT) |
| **Spec** | collect distributed sensor data · detect leaks, cracks, deformations · localise anomalies · evaluate risk · plan inspections |
| **Technologies** | IoT, LoRaWAN, time series, GIS |
| **Status** | Version 1 (MVP) done — 7 notebooks, simulated data (March–April 2026) |

---

## 1. The problem

Today, water utilities and bridge owners inspect **on a calendar**: every pipe, every pier, every N years, whether or not there is a problem.

- Leaks are found **late** — when water reaches the street or customers complain.
- A crack on a bridge is seen only at the **next visual inspection**, sometimes months later.
- Teams spend time where nothing is wrong, and miss what is going wrong between two visits.

**Consequences:** drinking water lost for weeks, water cut to a hospital, a sinkhole under a main road, a bridge closed in emergency, and repairs that cost far more than a planned one.

**The question the agent must answer:**

> From measurements sent every 15 minutes by LoRaWAN sensors, how can an agent **detect** a leak, a crack or a deformation, **localise** it, **evaluate its risk** and **plan the inspection** early enough — without inspecting everything blindly?

---

## 2. The vision

```mermaid
flowchart LR
    A["Today<br/>inspect everything<br/>on a calendar"] -->|sensors + agent| B["Tomorrow<br/>inspect only where<br/>the data says it matters"]
    B --> C["Fewer useless visits"]
    B --> D["Leaks found in hours,<br/>not weeks"]
    B --> E["Cracks followed<br/>day by day"]
    B --> F["Every decision<br/>explained with numbers"]
```

**Long-term vision:** one agent, many infrastructures (water, bridges, then gas, tunnels, dams), that turns raw sensor messages into a **ranked, explained work plan** for field teams — like a 24/7 engineer who never gets tired, and who always says *why*.

**Design principles**

1. **Explainable first.** Closing a bridge or cutting water to a hospital must be justified. Every alarm comes with its z-score, its sensors, its candidate location and its risk formula.
2. **Statistics before ML, ML before DL.** Start with what works with little data; add learning only when labelled history exists.
3. **Confirm before digging.** An uncertain alarm triggers a cheap acoustic survey, not an excavation.
4. **The agent checks itself.** It re-assesses risk every day, escalates when a deadline would be missed, and watches the health of its own sensors.

---

## 3. The agent loop

Every 15 minutes, the same loop runs:

```mermaid
flowchart LR
    S["📡 Sensors<br/>flow · pressure · acoustic<br/>strain · crack · tilt · vibration"] --> G["LoRaWAN<br/>gateway"]
    G --> I["1. Collect<br/>raw messages"]
    I --> C["2. Clean<br/>duplicates · limits<br/>gaps · frozen sensors"]
    C --> D["3. Detect<br/>z-score: fast + night<br/>Isolation Forest confirms"]
    D --> L["4. Localise<br/>fingerprints on the graph<br/>+ acoustic evidence"]
    L --> R["5. Evaluate risk<br/>likelihood × consequence<br/>+ GIS layer"]
    R --> P["6. Plan<br/>jobs · deadlines · teams<br/>shortest routes"]
    P --> A["7. Approve<br/>named human + audit log"]
    A --> T["👷 Field teams"]
    T -. "repair reports<br/>(future labels)" .-> D
    C -. "sensor health" .-> P
```

| Step | Question | Method | Notebook |
|---|---|---|---|
| Collect | What did the sensors send? | LoRaWAN-style messages (value, battery, signal) | `infra_monitoring.ipynb` |
| Clean | Can we trust it? | duplicates, physical limits, 15-min grid, interpolation, frozen-sensor check | `02_data_cleaning.ipynb` |
| Detect | Is something wrong, since when? | median baseline + z-score; fast watch & night watch; Isolation Forest confirmation | `03_anomaly_detection.ipynb`, `scripts/train_ml.py` |
| Localise | Where? | expected vs observed fingerprints (correlation), acoustic bonus, softmax | `04_localisation.ipynb` |
| Risk | How dangerous? | likelihood × consequence, GIS exposure (hospital, schools, road) | `05_risk.ipynb` |
| Plan | Who goes, when? | deadlines from risk level, EDF scheduling, Dijkstra routes | `06_inspection_planning.ipynb` |
| Bridge | Cracks & deformations | temperature regression + same loop, component incidents | `07_bridge_cracks.ipynb` |
| Approve | Who allows dispatch? | named reviewer + append-only JSONL audit log | `infrasentinel/audit.py` |

---

## 4. Architecture

### Version 2 (current)

```mermaid
flowchart TB
    subgraph Ingestion
        SIM["Simulator<br/>(notebooks 1 & 7)"]
    end
    subgraph Storage["Storage (CSV in data/)"]
        RAW["readings_raw.csv"]
        CLEAN["readings_clean.csv<br/>quality_flags.csv<br/>sensor_health.csv"]
        GIS["nodes · pipes · sensors<br/>places (GIS tables)"]
    end
    subgraph Agent["Agent (notebooks 2 → 7)"]
        DET["Detection"] --> LOC["Localisation"] --> RISK["Risk"] --> PLAN["Planning"]
    end
    subgraph Interface
        MAPS["HTML maps (folium)<br/>sensors · leaks · risk · routes · bridge"]
        TABLES["CSV tables<br/>incidents · candidates · plan"]
    end
    subgraph Evaluation
        KEY["Answer key<br/>events.csv · bridge_events.csv"]
    end
    SIM --> RAW --> CLEAN --> DET
    GIS --> LOC
    GIS --> RISK
    PLAN --> MAPS
    PLAN --> TABLES
    KEY -. "grading" .-> DET
    KEY -. "grading" .-> LOC
    KEY -. "grading" .-> RISK
```

### Target architecture (vision)

```mermaid
flowchart LR
    subgraph Field
        SEN["LoRaWAN sensors<br/>(battery, years)"]
        GW["Gateways"]
    end
    subgraph Platform
        NS["Network server<br/>ChirpStack / TTN"]
        MQ["MQTT broker"]
        TS[("TimescaleDB<br/>time series")]
        PG[("PostGIS<br/>network + places")]
        AG["Agent service<br/>(every 15 min)"]
        ML["Models<br/>stats → ML → DL"]
        HY["Hydraulic twin<br/>EPANET"]
    end
    subgraph People
        DB["Live dashboard"]
        AL["SMS / app alerts"]
        RP["Inspection reports<br/>(LLM-written, human-checked)"]
        TM["Field teams<br/>(mobile app)"]
    end
    SEN --> GW --> NS --> MQ --> TS
    TS --> AG
    PG --> AG
    ML <--> AG
    HY <--> AG
    AG --> DB
    AG --> AL
    AG --> RP
    AG --> TM
    TM -- "repair outcome = label" --> TS
```

---

## 5. The infrastructures

### Water network (notebooks 1–6)

Simulated district near Casablanca: **20 junctions** on a 4 × 5 grid, **31 pipes**, a reservoir at N01.

```
 N16 ── N17 ── N18 ── N19 ── N20
  │      │      │      │      │
 N11 ── N12 ── N13 ── N14 ── N15        🏥 Hospital near N14
  │      │      │      │      │         🏫 High school near N17
 N06 ── N07 ── N08 ── N09 ── N10        ═══ Main road N06 → N10
  │      │      │      │      │         🏫 Primary school near N08
 N01 ── N02 ── N03 ── N04 ── N05        🛒 Market near N02
 ▲ reservoir + depot
```

| Sensors | Count | Where | Why |
|---|---|---|---|
| Flow `F01` | 1 | reservoir outlet | any leak makes total flow rise |
| Pressure `S01–S09` | 9 | checkerboard of junctions | a leak lowers pressure most **near** it → localisation |
| Acoustic `A01–A10` | 10 | 10 oldest metal pipes | leaks hiss; old pipes leak most |

### Bridge (notebook 7)

90 m concrete road bridge (1978), 3 spans of 30 m, 2 piers, **11 sensors** every 30 min.

```
 abutment A      span 1        pier 1      span 2       pier 2      span 3      abutment B
     |=========================|=========================|=========================|
                 SG1                    SG2 CR1 ACC1 TMP1               SG3
                           SG4 TL1                    SG5 CR2 TL2
   x = 0 m                   30 m                       60 m                      90 m
```

SG = strain gauge (µε) · CR = crack meter (mm) · TL = tiltmeter (mrad) · ACC = accelerometer (natural frequency, Hz) · TMP = temperature

---

## 6. Data model

```mermaid
erDiagram
    NODES ||--o{ PIPES : "from / to"
    NODES ||--o{ SENSORS : "hosts (flow, pressure)"
    PIPES ||--o{ SENSORS : "hosts (acoustic)"
    SENSORS ||--o{ READINGS : sends
    INCIDENTS ||--|{ LEAK_CANDIDATES : "top 3"
    PIPES ||--o{ LEAK_CANDIDATES : "is candidate"
    INCIDENTS ||--|| INCIDENT_RISK : scored
    INCIDENT_RISK ||--o{ JOBS : creates
    PLACES }o--o{ PIPES : "exposure"

    NODES {
        string node_id
        float lat
        float lon
        float elevation_m
        string type
    }
    PIPES {
        string pipe_id
        string from_node
        string to_node
        int length_m
        int diameter_mm
        string material
        int age_years
    }
    SENSORS {
        string sensor_id
        string type
        string unit
        string location_id
        float valid_min
        float valid_max
    }
    READINGS {
        datetime timestamp
        string sensor_id
        float value
        float battery_pct
        int rssi_dbm
    }
    INCIDENTS {
        string incident_id
        datetime start
        datetime end
        string kind
        float max_suspicion
    }
    LEAK_CANDIDATES {
        string incident_id
        int rank
        string pipe_id
        float confidence_pct
    }
    INCIDENT_RISK {
        string incident_id
        float likelihood
        float consequence
        float risk
        string level
    }
    JOBS {
        string job
        string kind
        string team
        datetime start
        datetime deadline
    }
    PLACES {
        string name
        string kind
        float weight
        float lat
        float lon
    }
```

| Dataset | Format | Volume | Frequency |
|---|---|---|---|
| Water readings | time series (CSV) | 20 sensors × 5 856 instants ≈ **112 000 messages** | 15 min |
| Bridge readings | time series (CSV) | 11 sensors × 2 928 instants ≈ 32 000 values | 30 min |
| Network & places | GIS tables | 20 nodes, 31 pipes, 4 places + main road | static |
| Answer key | events | 4 water events, 3 bridge events | — |

---

## 7. How each step works (the math, in short)

### Detect — "how far from normal?"

```mermaid
flowchart LR
    M["measured value"] --> Z
    N["normal value<br/>water: median of same weekday/weekend, same 15-min slot<br/>bridge: a + b × temperature"] --> Z
    Z["z = (measured − normal) / σ"] --> F{"fast watch<br/>z > 5, 2 readings<br/>(bridge: |z| > 6, 4 readings)"}
    Z --> S{"slow watch<br/>water: night mean 02–04 h, z > 6<br/>bridge: daily mean × √48, |z| > 6"}
    F -->|yes| A["🚨 alarm"]
    S -->|yes| A
```

- **Median, not mean:** one strange day cannot drag the normal value.
- **Night watch:** at 3 a.m. almost nobody uses water, so noise is small and a slow leak stands out (signal-to-noise).
- **Persistence:** a heavy truck gives one huge reading, damage stays → only lasting changes raise an alarm.
- **√n:** averaging n readings divides the noise by √n — a tiny shift becomes visible over a day.

### Localise — "which pipe?"

- Expected fingerprint of each pipe: `exp(−distance / 600 m)` for each pressure sensor.
- Compare with the observed fingerprint (correlation, not distance → independent of leak size).
- Acoustic sensor screaming → +0.5; quiet → −0.3.
- Softmax (sharpness 10) → a confidence % for the top 3 pipes.

### Risk — "how dangerous?"

```
risk = 100 × likelihood × consequence

likelihood  = 0.5 × alarm strength + 0.5 × localisation certainty
consequence = 0.35 × water lost + 0.20 × pipe size + 0.15 × fragility + 0.30 × exposure
exposure    = weight of nearby place × exp(−distance / 200 m)   (hospital 1.0, school 0.7, road 0.6, market 0.5)
```

| Risk | Level | Action |
|---|---|---|
| ≥ 50 | 🔴 critical | on-call team now (< 4 h) |
| 25–50 | 🟠 high | repair within 48 h |
| 10–25 | 🟡 medium | inspect within 2 weeks |
| < 10 | 🟢 low | keep watching |

Product, not average: a vague alarm next to the hospital must not outrank a certain leak.

### Plan — "who goes where?"

```mermaid
flowchart LR
    J["All jobs<br/>repairs · surveys · preventive checks · sensor repairs"] --> O["Sort: closest deadline first,<br/>then highest risk (EDF)"]
    O --> G["Give each job to the team<br/>that finishes it earliest<br/>(8 h days, Dijkstra travel)"]
    G --> N["Inside each day:<br/>nearest-neighbour order"]
    N --> M["Plan + Gantt + route map"]
    X{"Would a 'high' job<br/>miss its deadline?"} -->|yes| E["Escalate to on-call team"]
    O --> X
```

---

## 8. Results (simulated March–April 2026)

### Water network

| Event (hidden) | Detected | Delay | Localised | Risk level | Team on site |
|---|---|---|---|---|---|
| E01 burst on P08 (40 m³/h) | ✅ I01 | 15 min | P08 — 99.6 % | 🔴 critical (70) | 35 min after alarm (on-call) |
| E02 slow leak on P17 (0 → 15 m³/h) | ✅ I02 | 4 days (tiny at start) | P17 — 70.4 % | 🟠 high (29.7) | next morning 08:06 |
| E04 leak on P06 (8 m³/h) | ✅ I03 | 15 min | P06 — 99.4 % | 🟠 high (41) | 33 min — **escalated** (Saturday) |
| E03 frozen sensor S05 | ✅ flagged | — | — | maintenance task | week plan |
| *(no event)* | ⚠️ I04 false alarm | — | ~20 % each, no clear pipe | 🟡 medium (12.9) | cheap acoustic survey, no digging |

**3 / 3 real leaks** detected and ranked **#1** at the right pipe · **1 false alarm** in 2 months, correctly ranked last · dead battery (A07), frozen sensor (S05) and weak signal (S07) turned into maintenance jobs.

### Bridge

| Event (hidden) | Detected | Delay | Risk over time |
|---|---|---|---|
| B1 crack growing in span 2 | ✅ BI1 (CR1 → ACC1 → SG2) | 4 days | medium → high (28 Mar) → critical (5 Apr) |
| B2 pier 2 settlement | ✅ BI2 (CR2 + TL2 + SG5) | 1.5 h | critical at first alarm |
| B3 heavy truck (not damage) | ✅ ignored, logged as overload | — | — |

### Planning (week of 4 May 2026)

15 jobs (3 surveys, 9 preventive checks, 3 sensor repairs) for 2 teams in 2.5 days · all deadlines met · nearest-neighbour order cut driving from 24.0 km to 21.7 km.

### ML confirmation (v2)

26 Isolation Forest alarms, all within 2 h of a statistical alarm; no ML-only incident.
L2 (statistical only) and L3 (statistical + ML) detect the same 3 leaks and keep the same
1 false alarm — the ML layer adds a multivariate confidence score, not recall. This is
reported as a deliberate, explainable design choice, not as a performance gain.

---

## 9. Statistics first, then a confirmation ML layer

| | Statistics (v1, kept) | Isolation Forest (v2, added) | Deep learning (v3, later) |
|---|---|---|---|
| Who writes the rule | us | the model, from 62 features we choose | the model, rules **and** features |
| Data needed | days | the normal period only (unsupervised) | years / thousands of labels |
| Explainable | ✅ fully | 🟡 partly: score + top sensors | ❌ hard |
| Our use | baseline, z-score, regression, graph | multivariate confirmation of statistical alarms | CNN on acoustic spectrograms, drone images, GNN |

We have **no labelled failure history** and decisions must be **justified** → statistical
detectors remain the source of incidents. The Isolation Forest is deliberately a
**confirmation layer**: its alarms are kept only within 2 h of a statistical alarm, and it
adds a `ml_score` without changing incident boundaries. This gives a multivariate second
opinion while keeping the audit trail explainable. Every repair report becomes a label, so
the data for a stronger model builds up while the MVP runs.

---

## 10. Roadmap

```mermaid
timeline
    title From school project to pilot
    Version 1 — MVP (done) : Simulated water network + bridge : Clean · detect · localise · risk · plan : HTML maps, 7 notebooks
    Version 2 — Deployment-ready MVP (current) : Isolation Forest + MLflow : DVC data & evaluation : Audit log + approval gate : Docker + CI : 45 tests
    Version 3 — Pilot : Real LoRaWAN sensors (ChirpStack) : TimescaleDB + PostGIS : Live dashboard + SMS alerts : OR-Tools routing on OpenStreetMap roads
    Version 4 — Scale : More infrastructures (gas, tunnels) : DL on acoustic spectrograms and drone images : LLM-written inspection reports (human-checked)
```

| Current (v2) | Postponed |
|---|---|
| simulation of water network + bridge | real-time LoRaWAN data |
| cleaning + sensor health | deep learning models |
| fast + slow detection + Isolation Forest | EPANET hydraulic twin |
| top-3 localisation | real road network (osmnx) |
| risk with GIS layer | optimal routing (OR-Tools) |
| 2-team inspection plan | live dashboard, SMS alerts |
| bridge incidents + jobs | LLM reports, drone imagery |
| audit log + human approval | SSO / RBAC |
| DVC + MLflow + Docker + CI | cloud deployment |

---

## 11. Known limits (honest list)

- **Simulated data.** The 600 m fingerprint rule matches the simulator; a real network needs a hydraulic model (EPANET).
- **Time split:** the statistical baseline is evaluated on the whole simulated period; the ML model trains only before `2026-03-11` and is then evaluated on the rest. A stricter tri-partition is the next step.
- **Weights are choices**, not physics (risk weights, 200 m exposure range) — to be agreed with the utility.
- **Bridge:** linear temperature effect, no thermal lag, 2 months of simulated data only.
- **Planning:** greedy + nearest neighbour, not optimal; straight grid streets.
- **ML:** unsupervised and confirmation-only; 26 alarms on this dataset, no recall gain over
  the statistical detectors. It is a confidence layer, not a replacement.
- **DVC remote:** local `dvc-storage/` committed for offline demo, not a production object store.
- **Audit:** local JSONL; no tamper-evident signature, no SIEM integration yet.

---

## 12. Repository map & how to run

```
infrasentinel/
├── infrasentinel/                agent package: clean, detect, ml, localise, risk, plan, bridge, audit
├── app/                          Streamlit: overview, incidents, plan/approval, sensors, bridge, model
├── tests/                        39 pytest tests (unit, integration, dashboard, audit, ML)
├── scripts/                      bridge data, ML training, evaluation
├── models/                       Isolation Forest artifact + MODEL.json + LAST_RUN.json
├── results/                      evaluation outputs (DVC)
├── data/                         simulated CSV data (DVC)
├── docs/                         French model card, weekly sheets, defence material
├── infra_monitoring.ipynb … 07_bridge_cracks.ipynb
├── dvc.yaml / dvc.lock / data.dvc
├── Dockerfile / Makefile / .github/workflows/ci.yml
└── PROJECT.md                    this file
```

```bash
# once
python -m venv .venv
# Windows: .venv\Scripts\activate    Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt
dvc pull

pytest
python -m infrasentinel
streamlit run app/Home.py
```

# then open each notebook in order and run: Kernel → Restart & Run All

---

## 13. What was added for the 3-week delivery

| Need | Implementation |
|---|---|
| Required ML | `infrasentinel/ml.py`: 62 features, Isolation Forest, normalized threshold, joblib artifact |
| ML lifecycle | `scripts/train_ml.py`: train only before 2026-03-11, metrics, MLflow run + model registry |
| Data versioning | DVC: `data.dvc`, `dvc.yaml` evaluation stage, local remote `dvc-storage/` |
| Reproducible evaluation | `scripts/evaluate.py` → `results/evaluation.json` + CSV tables |
| Bridge end-to-end | `infrasentinel/bridge.py` + `app/pages/4_Bridge.py`; crack/settlement/truck scenarios |
| Guardrails | `infrasentinel/audit.py`, `--approve --reviewer`, dry run by default, DataError messages |
| App robustness | missing data handled with actionable messages; new model page; `ml_score` on incidents |
| Delivery | Dockerfile, CI, pinned requirements, ruff/mypy, 45 tests, README + French docs |

Each notebook ends with a **Q&A section** ("why this and not that?") for the oral defence. Maps are saved as HTML — open them in a browser.

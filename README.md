# InfraSentinel

**An agent that watches a water network and a bridge through IoT (LoRaWAN) sensors.**
It detects leaks, cracks and deformations, localises them, evaluates risk, plans inspections and keeps a human approval / audit trail.

School project #39 — *Agent de surveillance d'infrastructures (IoT)* · Module « Développement et déploiement d'applications intelligentes »
Team: Abdessalam OUAZRI · Mouad BERRAMI (group G1)

➡️ Full description, diagrams, design decisions and results: **[PROJECT.md](PROJECT.md)**  
➡️ French model card: **[docs/MODEL_CARD.md](docs/MODEL_CARD.md)**

## Results (simulated data, March–April 2026)

- **3 / 3 real leaks detected** (burst in 15 min, slow leak in 4 days), true pipe ranked **#1** every time
- **1 false alarm** in 2 months, ranked last and handled by a cheap acoustic survey instead of digging
- **Bridge**: crack growth and pier settlement detected (4 days / 1.5 h), heavy truck ignored
- Every emergency team on site before its deadline; one escalated automatically on a Saturday
- ML confirmation layer: 26 multivariate alarms, all near a statistical alarm; no incident invented by ML
- 45 automated tests: unit, integration against the answer key, dashboard pages, audit, store

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements-dev.txt

dvc pull                                  # restore data/ and results/ (committed local remote)
pytest                                    # 45 tests
python -m infrasentinel                   # agent in the terminal (dry run)
python -m infrasentinel --approve --reviewer "Your Name"
streamlit run app/Home.py                 # dashboard, with the replay slider
```

The data and results are versioned with **DVC**; `dvc-storage/` is a small local remote
committed for offline reproducibility. In production, point DVC at S3/MinIO instead:

```bash
dvc remote add -d prod s3://bucket/infrasentinel
dvc push -r prod
```

## Machine learning and experiment tracking

```bash
python scripts/train_ml.py                # Isolation Forest + MLflow run + models/*.joblib
mlflow ui --backend-store-uri file:./mlruns
dvc repro                                 # reproducible evaluation -> results/
cat results/evaluation.json
```

The Isolation Forest is a **confirmation layer**: its alarms are kept only within 2 h of a
statistical alarm, and incidents are built from statistical alarms only. It adds a
multivariate confidence score (`ml_score`) without inventing incidents. See the model card.

## Docker

```bash
dvc pull                                  # fetch data/ and results/ first
docker build -t infrasentinel .
docker run --rm -p 8501:8501 infrasentinel
# or: make docker
# http://localhost:8501
```

The image expects `data/` in the build context (the Dockerfile stops with a clear error
otherwise). `make docker` runs `dvc pull` first, so it works from a fresh clone.

## Repository map

| Path | Content |
|---|---|
| `infrasentinel/` | the agent as a Python package (one file per step) |
| `app/` | Streamlit dashboard: overview, incidents, plan/approval, sensors, bridge, model |
| `tests/` | pytest: unit, integration against the answer key, dashboard, audit, bridge, ML |
| `scripts/` | `generate_bridge_data.py`, `train_ml.py`, `evaluate.py` |
| `models/` | Isolation Forest artifact + metadata + last MLflow run |
| `results/` | evaluation outputs (DVC-tracked) |
| `docs/` | French model card, weekly follow-up sheets, defence material |
| `data/` | simulated CSV data (DVC-tracked) |
| `*.ipynb` | the 7 notebooks, step by step, each with a Q&A section |

## Architecture (simple design patterns)

| Pattern | Where | Why |
|---|---|---|
| Facade | `agent.py` → `run_agent()` | one entry point for app, CLI, DVC and tests |
| Strategy | `detectors.py` → `DETECTORS` | add a detector (e.g. Isolation Forest) = add one function |
| Repository | `repository.py` | CSV today, BattLeDIM / LoRaWAN tomorrow, nothing else changes |
| Config object | `config.py` → `Settings` | every threshold in one place |
| Audit / human gate | `audit.py` | append-only JSONL, named approval before dispatch |

```
collect → clean → detect (fast + night + ML confirmation) → localise (graph fingerprints)
        → risk (likelihood × consequence + GIS) → plan (EDF + Dijkstra)
        → bridge (thermal regression + z-score) → audit → dashboard
```

## Limits

- Simulated data: metrics are a proof of concept, not a field guarantee.
- The ML model does not improve recall on this dataset; it improves confidence and
  multivariate coverage. No drift detection / automatic retraining yet.
- The bridge model is physics-inspired and linear in temperature; a real bridge needs
  more sensors, wind/traffic features and engineering validation.
- The local DVC remote and the local audit log are deliberate MVP choices.

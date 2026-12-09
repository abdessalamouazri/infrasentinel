# 🛰️ InfraSentinel

**An agent that watches a water network and a bridge through IoT (LoRaWAN) sensors.**
It detects leaks, cracks and deformations, localises them, evaluates their risk and plans the inspections.

School project #39 — *Agent de surveillance d'infrastructures (IoT)* · Module « Développement et déploiement d'applications intelligentes »
Team: Abdessalam OUAZRI · Mouad BERRAMI (group G1)

➡️ Full description, vision, diagrams and results: **[PROJECT.md](PROJECT.md)**

## Results (simulated data, March–April 2026)

- 3 / 3 real leaks detected (burst in 15 min, slow leak in 4 days) and the true pipe ranked **#1** every time
- 1 false alarm in 2 months — ranked last, handled by a cheap acoustic survey instead of digging
- Bridge: crack and pier settlement detected, heavy truck ignored
- Every emergency team on site before its deadline (one escalated automatically on a Saturday)

## Quick start

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate      Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt

pytest -q                              # 23 tests
python -m infrasentinel                # run the agent in the terminal
streamlit run app/Home.py              # the dashboard (use the "Replay" slider)
```

The `data/` folder already contains the simulated network and readings.
To regenerate them, run `infra_monitoring.ipynb`.

## Repository map

| Path | Content |
|---|---|
| `infrasentinel/` | the agent as a Python package (small files, one step each) |
| `app/` | Streamlit dashboard: overview, incidents, plan, sensors |
| `tests/` | pytest: unit, integration against the answer key, dashboard pages |
| `infra_monitoring.ipynb` … `07_bridge_cracks.ipynb` | the 7 notebooks, step by step, each with a Q&A section |
| `data/` | simulated CSV data + HTML maps |

## Architecture (simple design patterns)

| Pattern | Where | Why |
|---|---|---|
| Facade | `agent.py` → `run_agent()` | one entry point for the app, the CLI and the tests |
| Strategy | `detectors.py` → `DETECTORS` | add a detector (e.g. Isolation Forest) = add one function |
| Repository | `repository.py` | CSV today, BattLeDIM / LoRaWAN tomorrow, nothing else changes |
| Config object | `config.py` → `Settings` | every threshold in one place |

```
collect → clean → detect (z-score: fast + night watch) → localise (graph fingerprints)
        → risk (likelihood × consequence + GIS) → plan (EDF + Dijkstra) → dashboard
```

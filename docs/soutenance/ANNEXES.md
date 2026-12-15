# Annexes — InfraSentinel

## A. Schéma des données
- `nodes.csv` : nœuds du réseau (id, lat, lon, altitude, type).
- `pipes.csv` : conduites (id, extrémités, longueur, diamètre, matériau, âge).
- `sensors.csv` : capteurs (id, type, unité, localisation, limites physiques).
- `readings_raw.csv` : mesures longues (timestamp, sensor_id, value, battery, RSSI).
- `events.csv` : vérité terrain des fuites (start, end, location_id, type).
- `bridge_sensors.csv`, `bridge_readings_raw.csv`, `bridge_events.csv` : pont.

## B. Formules
- z-score : `z = (x - médiane) / (1.4826 × MAD)`.
- Incident : alarmes fusionnées si `start <= last_end + 24 h`.
- Risque : `risk = 100 × likelihood × consequence`.
- Conséquence : `0.3 × importance + 0.7 × sévérité`.
- Score ML normalisé : `(raw - mean_train) / std_train`, seuil 4,0.
- Pont : `sensor ≈ a + b × T`, puis `z = résidu / sigma_train`.

## C. Commandes
```bash
dvc pull
python -m infrasentinel --until 2026-04-30
python -m infrasentinel --approve --reviewer "Nom"
python scripts/train_ml.py
mlflow ui --backend-store-uri file:./mlruns
dvc repro
pytest
ruff check .
mypy infrasentinel app scripts
docker build -t infrasentinel . && docker run --rm -p 8501:8501 infrasentinel
```

## D. Résultats détaillés
Voir `results/evaluation.json`, `results/grading.csv`, `results/incidents.csv`,
`results/plan.csv`, `results/bridge_incidents.csv`, `results/bridge_jobs.csv`.
Ces fichiers sont produits par `scripts/evaluate.py` et suivis par DVC.

## E. Répartition du travail
| Domaine | Abdessalam | Mouad |
|---|---|---|
| Simulation, graphe, nettoyage | lead | support |
| Détection, localisation | lead | support |
| Risque, planification | support | lead |
| Dashboard, intégration | support | lead |
| Pont, ML, DVC/MLflow, audit | lead | support |
| Tests, Docker, CI, documentation | binôme | binôme |

## F. Questions probables à l'oral
1. Pourquoi un Isolation Forest et pas un autoencodeur ? → peu de données, explicabilité,
   coût, et le ML n'est qu'une confirmation.
2. Pourquoi le ML ne crée-t-il pas d'incident ? → garde-fou : ±2 h d'une alarme statistique,
   incidents construits sur le statistique.
3. Comment évite-t-on la fuite de données ? → entraînement avant le 11 mars uniquement.
4. Pourquoi DVC si les données sont petites ? → reproductibilité, versionnement, stage
   d'évaluation, future montée en charge.
5. Que se passe-t-il si un capteur tombe ? → santé capteur, maintenance task, exclusion.
6. Pourquoi une approbation humaine ? → sécurité, responsabilité, audit.
7. Quelle est la limite principale ? → données simulées et représentation du pont.

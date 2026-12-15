# Fiche de suivi — Semaine 3 (9 → 15 décembre 2026)

## Objectifs
- Ajouter le volet ML demandé par le cadrage.
- Versionner les données et les modèles (DVC + MLflow).
- Intégrer le pont de bout en bout dans l'application.
- Ajouter les garde-fous (audit, approbation humaine, erreurs lisibles).
- Livrer Docker, CI, tests, documentation française et support de soutenance.

## Travaux réalisés
- Isolation Forest : 62 features multivariées, entraînement avant le 15 mars, seuil normalisé.
- Couche de confirmation : alarmes ML conservées seulement à ±2 h d'une alarme statistique ;
  les incidents restent construits sur le statistique ; `ml_score` ajouté aux incidents.
- `scripts/train_ml.py` : MLflow (run, paramètres, métriques, modèle enregistré).
- DVC : `data.dvc`, stage `evaluate`, remote local `dvc-storage/`, `dvc repro`.
- `scripts/evaluate.py` : résultats JSON/CSV reproductibles dans `results/`.
- Pont : `bridge.py`, régression thermique, détection fissure/tassement, camion ignoré,
  page Streamlit avec carte, timeline de risque et jobs.
- Audit : journal JSONL append-only, `--approve --reviewer`, dry run par défaut.
- Robustesse : `DataError`, messages actionnables, page modèle, comparaison L2/L3.
- Livraison : Dockerfile, CI GitHub Actions, requirements pinnés, ruff/mypy, 45 tests.
- Documentation : README, PROJECT, fiche modèle, fiches de suivi, support de soutenance.

## Difficultés / décisions
- Le ML n'améliore pas le rappel sur ce jeu : les fuites sont déjà visibles en univarié.
  Décision : l'utiliser comme confirmation multivariée, pas comme générateur d'incidents.
- Le remote DVC local est commité pour une démo hors ligne ; en production → S3/MinIO.
- Les revues de PR ne peuvent pas être fabriquées après réécriture de l'historique :
  point de transparence à présenter à l'oral.

## Validation
- `pytest` : 45 tests passent.
- `ruff check .` et `mypy infrasentinel app scripts` : OK.
- `python -m infrasentinel` : dry run, puis approbation tracée.
- `dvc repro` : évaluation reproductible.
- `docker build` / `docker run` : dashboard sur `http://localhost:8501`.

## Heures
| Membre | Heures | Commentaire |
|---|---:|---|
| Abdessalam OUAZRI | à compléter | |
| Mouad BERRAMI | à compléter | |

## Bilan
Le projet couvre désormais tout le cadrage : collecte, détection statistique **et ML**,
localisation, risque, planification, pont, interface, versionnement et garde-fous.

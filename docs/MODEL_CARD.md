# Fiche modèle — Isolation Forest InfraSentinel

## 1. Objet
Le modèle est une **couche de confirmation** pour le réseau d'eau. Les détecteurs
statistiques (z-score « fast » et « night ») disent si une mesure est loin de sa
normale ; l'Isolation Forest ajoute un avis **multivarié** : il apprend la forme
d'une fenêtre normale de 15 minutes sur plusieurs capteurs et signale les
horodatages inhabituels.

Le modèle **ne crée jamais d'incident seul**. Ses alarmes ne sont conservées que
si elles sont à moins de 2 h d'une alarme statistique ; les incidents sont
construits uniquement à partir des alarmes statistiques. Le score ML est ensuite
affiché comme confiance.

## 2. Données
- Source : `data/readings_raw.csv` (réseau d'eau simulé, 11 capteurs, 2026).
- Période d'entraînement : avant le `2026-03-15` (`Settings.train_end`), soit
  les données « normales » avant les fuites.
- Aucune étiquette d'événement n'est utilisée pour l'entraînement.
- Prétraitement : même nettoyage que l'agent (doublons, limites physiques,
  interpolation 4 pas, contrôle capteur gelé).
- 62 variables : z-scores directionnels des 20 capteurs, moyennes glissantes
  1 h / 6 h, maximum absolu, nombre de capteurs manquants.

## 3. Modèle
| Paramètre | Valeur |
|---|---|
| Algorithme | `sklearn.ensemble.IsolationForest` |
| Estimateurs | 200 |
| Contamination | 0.005 |
| `random_state` | 42 |
| Normalisation | `StandardScaler` appris sur la période normale |
| Score | `-score_samples`, normalisé en z-like |
| Seuil d'alarme | `ml_level = 4.0` (z-like) |
| Artefact | `models/isolation_forest.joblib` |
| Métadonnées | `models/MODEL.json` |
| Version MLflow | `infrasentinel-isolation-forest`, version 1 |
| Run MLflow | `92c4ac4ba7924d3999a12b2966e9b5a7` |
| Suivi local | `mlruns/` (ignoré par git) |

## 4. Résultats (jeu simulé)
- 3 / 3 fuites détectées, vraie conduite classée n°1 à chaque fois.
- 1 fausse alarme classée dernière (inspection acoustique, pas de terrassement).
- 26 alarmes ML, toutes proches d'une alarme statistique.
- Métriques d'entraînement : moyenne du score 0.425, écart-type 0.030,
  seuil brut 0.550 (seuil normalisé 4.12).

L'Isolation Forest **n'améliore pas le rappel** sur ce jeu : les fuites sont déjà
visibles en univarié. Son apport est la **confirmation multivariée** et un score
de confiance explicable, utile quand plusieurs capteurs dérivent ensemble.

## 5. Limites
- Données simulées : les performances ne sont pas une garantie terrain.
- Pas de dérive ni de réentraînement automatique dans ce MVP.
- La contamination fixe le taux d'alarmes attendu ; à revoir sur données réelles.
- Le modèle dépend de la qualité du nettoyage et de la température pour le pont.
- Pas de GPU, pas de deep learning : choix assumé de sobriété et d'explicabilité.

## 6. Usage sûr
- Le modèle propose, l'humain approuve (`AuditLog.approve`).
- Aucune action terrain automatique : le CLI est en `DRY RUN` par défaut.
- Les scores sont journalisés avec les incidents pour l'audit.
- Ne pas utiliser pour fermer un pont ou couper l'eau sans validation d'un ingénieur.

## 7. Reproduction
```bash
python scripts/train_ml.py          # entraîne + logue MLflow + écrit models/
mlflow ui --backend-store-uri file:./mlruns
python scripts/evaluate.py          # résultats dans results/
dvc repro                           # stage d'évaluation reproductible
```

# Soutenance — plan 20 min (12 min démo + 8 min Q&R)

## 0. Ouverture (1 min)
- Problème : inspections au calendrier, fuites vues trop tard.
- Promesse : un agent qui transforme 15 min de données IoT en plan expliqué.

## 1. Cadrage et architecture (2 min)
- 5 capacités : collecter, détecter, localiser, risquer, planifier + pont.
- Schéma `collecte → nettoyage → détection → localisation → risque → plan → audit`.
- Design patterns : façade, strategy, repository, config.

## 2. Démo live (7 min)
1. `streamlit run app/Home.py` → vue d'ensemble, replay au 11 mars.
2. Incidents : I01 (burst P08) → z-score, capteurs, top-3, risque critique.
3. Plan : urgence, tournée, routes ; formulaire d'approbation nominative.
4. Pont : fissure travée 2, tassement pile 2, camion ignoré, timeline de risque.
5. Modèle : comparaison L2/L3, 26 alarmes ML, score de confirmation.
6. CLI : `python -m infrasentinel --approve --reviewer "Nom"` → audit JSONL.

## 3. ML et reproductibilité (2 min)
- Isolation Forest : 62 features, entraînement avant le 11 mars, MLflow version 1.
- Garde-fou : alarmes ML à ±2 h d'une alarme statistique ; aucun incident inventé.
- DVC : `data.dvc`, stage `evaluate`, `dvc repro` ; résultats dans `results/`.
- 45 tests, ruff, mypy, Docker, CI.

## 4. Résultats et limites (1 min)
- 3/3 fuites, vraie conduite n°1, 1 fausse alarme, urgences à l'heure.
- Pont : 2 dégâts détectés, camion ignoré.
- Limites : données simulées, ML confirmatoire, pont linéaire, revues de PR non fabriquées.

## 5. Conclusion (1 min)
- Un MVP déployable, explicable et sûr.
- Prochaine étape : données réelles + EPANET + OR-Tools.

## Répartition de la parole
- Abdessalam : cadrage, détection/localisation, ML, pont.
- Mouad : architecture, risque/planification, dashboard, DVC/MLflow, audit.
- Chacun répond à au moins une question de Q&R.

## Checklist avant l'oral
- [ ] `dvc pull` puis `pytest` (45 tests)
- [ ] `streamlit run app/Home.py` testé hors ligne
- [ ] `python -m infrasentinel` fonctionne
- [ ] capture de secours (vidéo/GIF) si le live échoue
- [ ] PDF du rapport + annexes
- [ ] une question piège préparée pour chaque membre

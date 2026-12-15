# Fiche de suivi — Semaine 2 (2 → 8 décembre 2026)

## Objectifs
- Détecter les fuites avec un baseline statistique explicable.
- Localiser la conduite probable avec les empreintes du graphe.
- Calculer le risque (probabilité × conséquence + GIS).
- Planifier les équipes avec délais, EDF et plus courts chemins.

## Travaux réalisés
- Détecteur `fast` : z-score sur le créneau 15 min, confirmation sur 2 relevés.
- Détecteur `night` : moyenne journalière sur la fenêtre 02:00–04:00, bruit de nuit réduit.
- Fusion des alarmes proches en incidents (`merge_gap = 24 h`).
- Localisation : corrélation entre signature attendue et observée, bonus acoustique, softmax top-3.
- Risque : probabilité, conséquence, exposition GIS (hôpital, écoles, route), niveau et action.
- Planification : urgences critical/high, tournées de survey, EDF, routes Dijkstra.
- Pages Streamlit incidents et plan.

## Difficultés / décisions
- Une fuite lente est détectable en 4 jours seulement : normal pour ce type de capteur.
- Une fausse alarme est conservée puis classée dernière → survey acoustique, pas de terrassement.
- Le planificateur est glouton : suffisant pour 2 équipes, optimalité reportée à OR-Tools.

## Validation
- 3/3 fuites détectées, vraie conduite classée n°1.
- 1 fausse alarme maximum, risque le plus faible.
- Toutes les urgences arrivent avant leur deadline.
- Tests d'intégration contre la vérité terrain.

## Heures
| Membre | Heures | Commentaire |
|---|---:|---|
| Abdessalam OUAZRI | à compléter | |
| Mouad BERRAMI | à compléter | |

## Prochaine semaine
Dashboard final, pont, ML obligatoire, DVC/MLflow, audit, Docker, CI et documentation.

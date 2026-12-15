# Fiche de suivi — Semaine 1 (25 novembre → 1er décembre 2026)

## Objectifs
- Comprendre le cadrage du projet #39 et choisir le périmètre (réseau d'eau + pont).
- Construire une simulation réaliste de capteurs LoRaWAN.
- Modéliser le réseau comme un graphe et poser les tables GIS.
- Nettoyer les mesures et suivre la santé des capteurs.

## Travaux réalisés
- Choix du scénario : 20 capteurs de débit/pression/acoustique, 11 capteurs de pont.
- Simulation de 2 mois de mesures (pas de 15 min, bruit, pannes, valeurs aberrantes).
- Création de `nodes.csv`, `pipes.csv`, `sensors.csv`, `places.csv`, `readings_raw.csv`, `events.csv`.
- Graphe NetworkX : positions, longueurs, diamètres, plus court chemin.
- Nettoyage : doublons, limites physiques, interpolation limitée, capteurs gelés, batterie/RSSI.
- Premiers tests et structure du package Python.

## Difficultés / décisions
- Données réelles indisponibles → simulation déterministe (seed) et vérité terrain séparée.
- Rue modélisée en grille simple pour garder le routage compréhensible.
- Les seuils physiques sont documentés dans `sensors.csv` (`valid_min`, `valid_max`).

## Validation
- Les tables sont cohérentes et reproductibles.
- Le nettoyage conserve les événements et signale les capteurs défaillants.
- `pytest` sur les premiers modules.

## Heures
| Membre | Heures | Commentaire |
|---|---:|---|
| Abdessalam OUAZRI | à compléter | |
| Mouad BERRAMI | à compléter | |

## Prochaine semaine
Détection des fuites, localisation top-3, calcul du risque et planification.

# InfraSentinel — Rapport de projet
**Projet #39 — Agent de surveillance d'infrastructures (IoT)**  
Abdessalam OUAZRI · Mouad BERRAMI — G1  
Module « Développement et déploiement d'applications intelligentes »

> Version livrée : MVP déployable (statistique + ML de confirmation, pont, DVC, MLflow,
> audit, Docker, CI). Les annexes contiennent les schémas, formules, commandes et résultats détaillés.

## 1. Contexte et problème

Les gestionnaires d'infrastructures inspectent souvent au calendrier : chaque conduite,
chaque pile de pont, tous les N ans, qu'il y ait un problème ou non. Les fuites sont donc
découvertes quand l'eau atteint la rue, et une fissure quand elle devient visible. Résultat :
eau potable perdue, coupures, affaissements, fermetures d'urgence et réparations plus chères.

Le projet répond à une question simple : **à partir de mesures IoT envoyées toutes les
15 minutes, comment détecter, localiser, évaluer et planifier une intervention assez tôt,
sans inspecter aveuglément ?** Le périmètre couvre un réseau d'eau (20 capteurs) et un pont
(11 capteurs), sur des données simulées de mars–avril 2026.

## 2. Objectifs et démarche

Le cadrage impose cinq capacités : collecter, détecter, localiser, évaluer le risque et
planifier. Il demande aussi un volet **machine learning**. Nous avons donc conservé un
baseline statistique explicable et ajouté un **Isolation Forest** comme couche de
confirmation multivariée, sans lui donner le droit de créer seul un incident.

La démarche est reproductible : données simulées déterministes, vérité terrain séparée,
notebooks pas à pas, package Python, tests automatisés et évaluation rejouable par DVC.

## 3. Architecture et boucle de l'agent

```
collecte → nettoyage → détection (fast + night + ML) → localisation (graphe)
        → risque (probabilité × conséquence + GIS) → planification (EDF + Dijkstra)
        → pont (régression thermique) → approbation humaine → audit → dashboard
```

- **Façade** : `run_agent()` est le point d'entrée unique (CLI, app, tests, DVC).
- **Stratégie** : chaque détecteur est une fonction dans `DETECTORS` ; ajouter l'Isolation
  Forest n'a pas modifié le reste du pipeline.
- **Repository** : les CSV sont lus derrière `CsvRepository` ; un futur connecteur
  BattLeDIM/LoRaWAN renvoie les mêmes tables.
- **Config** : tous les seuils sont dans `Settings`.
- **Audit** : journal JSONL append-only et approbation nommée avant tout envoi terrain.

L'application Streamlit expose six pages : vue d'ensemble, incidents, plan/approbation,
santé des capteurs, pont et modèle ML. Le curseur « Replay » permet de revoir ce que
l'agent savait à une date donnée, sans tricher avec le futur.

## 4. Choix techniques

### 4.1 Détection statistique
Pour chaque capteur, on apprend une valeur normale (médiane) et un écart-type robuste.
Le z-score mesure l'écart. Le détecteur **fast** exige 2 relevés consécutifs au-dessus du
seuil ; le détecteur **night** compare les moyennes journalières en tenant compte du bruit
de nuit. Les alarmes proches sont fusionnées en incidents (fenêtre 24 h).

### 4.2 Localisation
Le réseau est un graphe NetworkX. Chaque fuite produit une empreinte de pression
attendue sur les capteurs ; on compare cette empreinte à l'observée (corrélation), on
ajoute un bonus acoustique, puis un softmax donne le top-3 des conduites candidates.
Une alarme incertaine déclenche d'abord une survey acoustique, pas une excavation.

### 4.3 Risque et planification
Le risque = **probabilité × conséquence**. La conséquence combine l'importance de
l'infrastructure et l'exposition GIS (hôpital, écoles, route principale). Le niveau
(critical/high/medium/low) fixe l'action et le délai. Les urgences sont dispatchées ;
les autres jobs sont ordonnancés par EDF avec des routes Dijkstra et des horaires 8 h–16 h.

### 4.4 Machine learning
L'Isolation Forest apprend la forme de fenêtres normales de 15 minutes sur **62 features** :
z-scores des capteurs, moyennes 1 h/6 h, maximum absolu et nombre de capteurs manquants.
Il est entraîné uniquement avant le **11 mars 2026** (période normale), avec 200 arbres et
une contamination de 0,5 %. Le score est normalisé en z-like ; le seuil d'alarme est 4,0.

Point clé : ses alarmes ne sont conservées que si elles sont à **moins de 2 h** d'une
alarme statistique. Les incidents sont construits uniquement à partir du statistique.
Le modèle ajoute donc un `ml_score` de confiance, mais **n'invente jamais d'incident**.
Il est versionné dans MLflow (`infrasentinel-isolation-forest`, version 1) et sauvegardé
en joblib. La fiche modèle détaille les limites.

### 4.5 Pont
Le pont est traité comme un ensemble de composants (travées, piles, culées). Pour chaque
capteur structural, une régression linéaire sur la température de tablier apprend la
réponse thermique normale ; le résidu est normalisé en z-score. On détecte une fissure
(CR1) et un tassement de pile (CR2/TL2/SG5), tout en ignorant un camion isolé. Chaque
composant devient un incident avec une timeline de risque et des jobs.

### 4.6 Données, modèles et garde-fous
- **DVC** : `data.dvc` versionne les données ; le stage `evaluate` reproduit les résultats.
  Le remote local `dvc-storage/` est commité pour une démonstration hors ligne.
- **MLflow** : run, paramètres, métriques, artefacts et modèle enregistré.
- **Audit** : chaque run et chaque approbation sont journalisés ; le CLI est en dry run
  par défaut et exige `--approve --reviewer`.
- **Robustesse** : erreurs de données lisibles (`DataError`), page d'erreur actionnable,
  page modèle, `ml_score` affiché sur les incidents.

## 5. Résultats

| Indicateur | Résultat |
|---|---|
| Fuites réelles détectées | **3 / 3** |
| Vraie conduite classée n°1 | **3 / 3** |
| Délai fuite brutale | **15 min** |
| Délai fuite lente | **4 j 4 h** |
| Fausses alarmes | **1** (P26, risque 12,9, medium) |
| Urgences avant deadline | **toutes** |
| Pont : fissure / tassement | **détectés** (4 j / 1,5 h) |
| Pont : camion lourd | **ignoré** |
| Alarmes ML | **26**, toutes proches d'une alarme statistique |
| Tests | **45 / 45** |

La comparaison L2 (statistique seule) et L3 (statistique + ML) donne les mêmes résultats
de détection : le ML n'améliore pas le rappel sur ce jeu, car les fuites sont déjà
visibles en univarié. Son apport est la **confirmation multivariée** et un score de
confiance, utile quand plusieurs capteurs dérivent ensemble. C'est un résultat honnête,
présenté comme tel dans la fiche modèle.

## 6. Limites, sécurité et perspectives

- Données simulées : les métriques ne valent pas garantie terrain.
- Le pont suppose un effet thermique linéaire, sans vent ni trafic.
- Le ML est non supervisé et confirmatoire ; pas de dérive ni de réentraînement automatique.
- Le planificateur est glouton, pas optimal ; les rues sont une grille.
- Le remote DVC local et le journal d'audit local sont des choix MVP, pas de production.
- Une revue de PR réelle ne peut pas être fabriquée après réécriture de l'historique :
  point de transparence à assumer à l'oral.

Perspectives : données réelles BattLeDIM/Z24, modèle hydraulique EPANET, OR-Tools pour le
routage, TimescaleDB/PostGIS, alertes SMS, puis deep learning sur spectrogrammes
acoustiques et images de drone. Chaque rapport de réparation devient une étiquette pour
améliorer le modèle.

## Conclusion

InfraSentinel transforme des mesures IoT brutes en **plan de travail classé et expliqué**.
Le baseline statistique reste la source des incidents ; l'Isolation Forest apporte une
confirmation multivariée ; le pont, l'audit, DVC, MLflow, Docker et les 45 tests font
passer le projet d'un notebook à un MVP déployable. La prochaine étape est la confrontation
à des données réelles, avec un ingénieur dans la boucle.

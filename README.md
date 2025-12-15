# Détection comportementale de programmes suspects (Python)

Projet complet sur 3 semaines : collecteur d'événements système, génération de datasets, features + modèles, détection temps réel.

## Structure
- `src/behavior_collector.py` : agent léger qui capture en continu
  - métriques système (CPU %, RAM utilisée, IO disque read/write, somme des threads)
  - connexions réseau sortantes (nb, ports, adresses distinctes)
  - événements fichiers (create/delete/modify/move) via watchdog
  - sortie JSONL avec horodatage en millisecondes
- `src/scenarios/` : scénarios bénins et suspects simulés
- `src/dataset_builder.py` : orchestration pour générer les datasets Benign et Malicious-like
- `data/` : dossiers et fichiers de sortie des datasets

## Prérequis
- Python 3.10+
- Windows (testé), fonctionne aussi Linux/Mac (watchdog s'adapte)

## Installation
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

## Utilisation
- Lancer l’agent seul (exemple) :
```powershell
python src/behavior_collector.py --output data\\events.jsonl --watch-dir . --interval-ms 500
```

- Générer datasets (bénin et suspect) :
```powershell
python src/dataset_builder.py --benign 10000 --malicious 8000
```

Par défaut, les scénarios s’exécutent dans un répertoire temporaire sous `data\\scenarios_run` afin de ne pas toucher à vos fichiers personnels.

## Sécurité
- Interdiction formelle de télécharger ou exécuter du vrai malware.
- Les comportements suspects sont simulés dans un dossier isolé.

## Étapes suivantes
- Semaine 2 : feature engineering (fenêtres 10s, ≥15 features) et comparaison des modèles.
- Semaine 3 : détection en temps réel (`realtime_detector.py`) + interface.

## Semaine 2 — Features et modèles
- Extraire des features sur fenêtres glissantes 10 s:
```powershell
python src/model_training.py --benign-jsonl data\benign.jsonl --malicious-jsonl data\malicious.jsonl --window-ms 10000 --stride-ms 2000 --export-csv data\features.csv
```
- Le script entraîne et compare:
  - Unsupervised: `IsolationForest`, `OneClassSVM`, `LOF(novelty)` (AUC + taux de faux positifs sur bénin)
  - Supervised: `RandomForest`, `XGBoost` (AUC + classification report)
- Les features incluent: compte d’événements, stats CPU/RAM/threads, IO/s, ratio write/read, stats réseau (ports/adresses distinctes, entropie), métriques fichiers (create/delete/modify/move, files/sec), entropie des chemins, burstiness (CV inter-arrivées), profondeur moyenne des chemins, extensions distinctes, etc.

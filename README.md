# 🛡️ Détection Comportementale de Programmes Suspects via Machine Learning

Système complet de détection comportementale d'anomalies en Python capable de distinguer, en temps réel, un comportement système normal d'un comportement suspect simulé (ransomware-like, scan réseau, keylogger-like, etc.) à l'aide de techniques de Machine Learning.

[![Python 3.10+](https://img.shields.io/badge/python-3.10+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

## 📋 Table des matières

- [Vue d'ensemble](#-vue-densemble)
- [Architecture](#-architecture)
- [Installation](#-installation)
- [Utilisation](#-utilisation)
- [Fonctionnalités](#-fonctionnalités)
- [Modèles ML](#-modèles-ml)
- [Features](#-features)
- [Docker](#-docker)
- [Explicabilité](#-explicabilité)
- [Tests](#-tests)
- [Sécurité](#-sécurité)
- [Performance](#-performance)
- [Contribution](#-contribution)

## 🎯 Vue d'ensemble

Ce projet implémente un système de détection comportementale en 3 modules :

1. **Collecteur d'événements système** : Agent léger qui capture les métriques système
2. **Générateur de dataset** : Scénarios bénins + scénarios suspects simulés
3. **Détecteur ML en temps réel** : Détection et alerte avec latence < 2s

### ⚠️ Règles de sécurité

**INTERDICTION FORMELLE** : Exécuter ou télécharger du vrai malware. Tous les comportements suspects sont **simulés** dans un environnement isolé.

## 🏗️ Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                  SYSTÈME DE DÉTECTION                       │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌──────────────┐      ┌──────────────┐      ┌──────────┐ │
│  │  Collecteur  │ ───> │   Features   │ ───> │  Modèle  │ │
│  │  d'événements│      │  Engineering │      │    ML    │ │
│  └──────────────┘      └──────────────┘      └──────────┘ │
│         │                     │                     │      │
│         v                     v                     v      │
│  ┌──────────────────────────────────────────────────────┐ │
│  │              Dataset JSONL                           │ │
│  │  • Processus (CPU, RAM, IO, threads)                 │ │
│  │  • Réseau (connexions, ports, adresses)              │ │
│  │  │  Fichiers (create/delete/modify/move)             │ │
│  └──────────────────────────────────────────────────────┘ │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐ │
│  │          Détection Temps Réel                        │ │
│  │  • Interface Streamlit (Web UI)                      │ │
│  │  • Interface CLI colorée                             │ │
│  │  • Latence < 2s, RAM < 80 Mo                         │ │
│  └──────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────────┘
```

## 📦 Installation

### Prérequis

- Python 3.10+
- Windows, Linux ou macOS
- 4 GB RAM minimum
- 1 GB espace disque

### Installation standard

```bash
# Cloner le repository
git clone <repository-url>
cd D-tection-comportementale-de-programmes-suspects-via-Machine-Learning

# Créer un environnement virtuel
python -m venv .venv

# Activer l'environnement virtuel
# Windows
.\.venv\Scripts\Activate.ps1
# Linux/Mac
source .venv/bin/activate

# Installer les dépendances
pip install -r requirements.txt

# (Optionnel) Installer les dépendances pour fonctionnalités avancées
pip install -r requirements-optional.txt
```

### Installation avec Docker

```bash
# Construire l'image
docker-compose build

# Lancer le service de détection UI
docker-compose up detector-ui
```

## 🚀 Utilisation

### Pipeline complet (3 semaines)

#### Semaine 1 : Collecte et génération du dataset

```bash
# 1. Générer les datasets (bénin + malveillant)
python src/dataset_builder.py --benign 10000 --malicious 8000

# Les datasets seront sauvegardés dans:
# - data/benign.jsonl (≥10,000 événements)
# - data/malicious.jsonl (≥8,000 événements)
```

**Scénarios malveillants simulés** (5 scénarios) :
- 🔥 **Burst de fichiers** : Création/suppression de ~10,000 fichiers en < 30s
- 🌐 **Scan réseau** : > 100 connexions/s sur ports aléatoires
- 📄 **Lecture sensible** : Lecture répétée d'un fichier dummy (`fake_passwd`)
- 🔒 **Ransomware-like** : Chiffrement rapide de nombreux petits fichiers
- 💥 **Brute-force** : Boucle intensive CPU discrète

#### Semaine 2 : Feature engineering et modèles ML

```bash
# 2. Entraîner les modèles ML
python src/model_training.py \
    --benign-jsonl data/benign.jsonl \
    --malicious-jsonl data/malicious.jsonl \
    --window-ms 10000 \
    --stride-ms 2000 \
    --export-csv data/features.csv \
    --save-models \
    --models-dir models

# Modèles sauvegardés dans models/:
# - isolationforest.pkl
# - oneclasssvm.pkl
# - lofnovelty.pkl
# - randomforest.pkl
# - xgboost.pkl
```

**Résultats attendus** :
- **Isolation Forest** : AUC ~0.89, FP rate ~0.19
- **One-Class SVM** : AUC ~0.84, FP rate ~0.17
- **LOF (novelty)** : AUC ~0.37, FP rate ~0.05
- **Random Forest** : AUC ~0.93, Précision ~0.93
- **XGBoost** : AUC ~0.93, Précision ~0.93

#### Semaine 3 : Détection en temps réel

**Option 1 : Interface Streamlit (Web UI)**

```bash
python src/realtime_detector.py
# Ouvrir http://localhost:8501 dans le navigateur
```

**Option 2 : Interface CLI colorée**

```bash
python src/cli_detector.py \
    --model models/isolationforest.pkl \
    --watch-dir /path/to/monitor \
    --threshold 0.5 \
    --interval 2.0
```

### Utilisation du collecteur seul

```bash
# Collecter des événements système pendant 60 secondes
python src/behavior_collector.py \
    --output data/custom_events.jsonl \
    --watch-dir /path/to/watch \
    --interval-ms 500 \
    --duration 60
```

## ✨ Fonctionnalités

### Collecteur d'événements (`behavior_collector.py`)

- ✅ Métriques processus (CPU %, RAM, IO read/write, threads)
- ✅ Connexions réseau sortantes (ports, adresses distinctes)
- ✅ Accès fichiers (create/delete/modify/move)
- ✅ Horodatage précis (millisecondes)
- ✅ Sortie JSONL streamée
- ✅ Multi-threading pour performance optimale

### Générateur de dataset (`dataset_builder.py`)

- ✅ Orchestration des scénarios bénins et malveillants
- ✅ Isolation des scénarios dans `data/scenarios_run/`
- ✅ Configuration flexible (nombre d'événements, durée)
- ✅ Logs détaillés de l'exécution

### Entraînement de modèles (`model_training.py`)

- ✅ Extraction de 33 features sur fenêtres glissantes
- ✅ Comparaison de 5 modèles ML (3 non supervisés, 2 supervisés)
- ✅ Métriques complètes (AUC, précision, rappel, F1-score)
- ✅ Sauvegarde des modèles en pickle
- ✅ Export des features en CSV

### Détection temps réel

**Interface Streamlit** (`realtime_detector.py`) :
- ✅ Dashboard interactif avec graphiques en temps réel
- ✅ Contrôle démarrage/arrêt du collecteur
- ✅ Sélection du modèle à utiliser
- ✅ Configuration des paramètres (seuil, fenêtre, etc.)
- ✅ Historique des détections

**Interface CLI** (`cli_detector.py`) :
- ✅ Affichage coloré avec codes ANSI
- ✅ Alertes en temps réel
- ✅ Statistiques live (détections, scores, runtime)
- ✅ Latence < 2s
- ✅ RAM < 80 Mo

## 🤖 Modèles ML

### Modèles non supervisés (détection d'anomalies)

Entraînés uniquement sur données **bénignes**, détectent les anomalies par rapport à la normale.

| Modèle | Type | AUC | FP Rate | Avantages |
|--------|------|-----|---------|-----------|
| **Isolation Forest** | Arbre de décision | 0.893 | 0.188 | Rapide, scalable, détecte anomalies globales |
| **One-Class SVM** | SVM | 0.835 | 0.172 | Robuste, frontière non-linéaire |
| **LOF (novelty)** | Voisinage | 0.370 | 0.051 | Détecte anomalies locales, faible FP |

### Modèles supervisés (classification binaire)

Entraînés sur données **bénignes + malveillantes** avec labels.

| Modèle | AUC | Précision | Rappel | F1-Score |
|--------|-----|-----------|--------|----------|
| **Random Forest** | 0.927 | 0.932 | 0.921 | 0.920 |
| **XGBoost** | 0.932 | 0.932 | 0.921 | 0.920 |

### Recommandations

- **Production** : Random Forest ou XGBoost (meilleures performances)
- **Détection d'anomalies** : Isolation Forest (bon équilibre vitesse/précision)
- **Faible taux de faux positifs** : LOF (plus conservateur)

## 📊 Features

Le système extrait **33 features** sur des fenêtres glissantes de **10 secondes** :

### Catégories de features

#### 1. Métriques de processus (9 features)
- CPU : moyenne, écart-type, maximum
- RAM : moyenne, écart-type, maximum
- Threads : moyenne, écart-type, maximum

#### 2. Métriques IO (3 features)
- Taux de lecture (bytes/s)
- Taux d'écriture (bytes/s)
- Ratio écriture/lecture

#### 3. Métriques réseau (6 features)
- Connexions sortantes : moyenne, écart-type, maximum
- Entropie des ports
- Ports distincts
- Adresses distinctes

#### 4. Métriques fichiers (9 features)
- Compteurs : create, delete, modify, move
- Fichiers par seconde
- Entropie des chemins
- Burstiness (coefficient de variation inter-arrivées)
- Lectures de fichiers sensibles

#### 5. Métriques de chemins (6 features)
- Profondeur moyenne, écart-type, maximum
- Extensions distinctes
- Compteurs d'événements par type

## 🐳 Docker

### Services disponibles

Le projet fournit 4 services Docker via `docker-compose.yml` :

#### 1. Interface Web (detector-ui)

```bash
docker-compose up detector-ui
# Accès: http://localhost:8501
```

#### 2. Générateur de dataset (dataset-generator)

```bash
docker-compose --profile tools run dataset-generator
```

#### 3. Entraînement de modèles (model-trainer)

```bash
docker-compose --profile tools run model-trainer
```

#### 4. Détecteur CLI (detector-cli)

```bash
docker-compose --profile tools run detector-cli
```

### Pipeline complet avec Docker

```bash
# 1. Générer le dataset
docker-compose --profile tools run dataset-generator

# 2. Entraîner les modèles
docker-compose --profile tools run model-trainer

# 3. Lancer la détection
docker-compose up detector-ui
```

## 🔍 Explicabilité

Le module `explainability.py` utilise **SHAP** et **LIME** pour expliquer les prédictions.

### Installation

```bash
pip install shap lime matplotlib
```

### Utilisation

```bash
python src/explainability.py \
    --model models/randomforest.pkl \
    --features data/features.csv \
    --output-dir explanations
```

### Visualisations générées

- **SHAP Summary Plot** : Importance globale des features
- **SHAP Importance Bar** : Classement des features par importance
- **SHAP Dependence Plots** : Impact de chaque feature sur la prédiction
- **LIME Explanations** : Explications locales pour échantillons individuels

## 🧪 Tests

### Tests manuels

```bash
# 1. Générer un petit dataset
python src/dataset_builder.py --benign 1000 --malicious 800

# 2. Entraîner un modèle rapide
python src/model_training.py --save-models

# 3. Tester la détection CLI
python src/cli_detector.py --model models/isolationforest.pkl --watch-dir .

# 4. Dans un autre terminal, déclencher un comportement suspect
python src/scenarios/burst_files.py
```

### Tests automatisés (optionnel)

```bash
pip install pytest pytest-cov
pytest tests/ -v --cov=src
```

## 🔒 Sécurité

### Mesures de sécurité implémentées

- ✅ Isolation des scénarios dans `data/scenarios_run/`
- ✅ Aucune exécution de code externe
- ✅ Validation des entrées utilisateur
- ✅ Pas de privilèges élevés requis
- ✅ Fichiers sensibles dummy (fake_passwd)

### Bonnes pratiques

- **NE JAMAIS** utiliser de vrai malware
- **NE JAMAIS** exécuter sur un système de production sans validation
- **TOUJOURS** tester dans un environnement isolé (VM, conteneur)
- **TOUJOURS** revoir le code des scénarios avant exécution

## ⚡ Performance

### Collecteur d'événements

- **Latence** : < 100ms par événement
- **RAM** : < 80 Mo
- **CPU** : < 5% (sur i5 moderne)
- **Threading** : 3 threads (processus, réseau, fichiers)

### Détection temps réel

- **Latence de détection** : < 2s
- **Throughput** : ~500 événements/s
- **Fenêtre d'analyse** : 10s
- **RAM** : < 150 Mo (collecteur + détecteur)

### Entraînement des modèles

| Modèle | Temps d'entraînement | RAM | Features |
|--------|---------------------|-----|----------|
| Isolation Forest | ~2s | 200 MB | 33 |
| Random Forest | ~5s | 300 MB | 33 |
| XGBoost | ~8s | 400 MB | 33 |

*Temps mesurés sur ~2400 fenêtres, CPU i7-9700K*

## 📁 Structure du projet

```
.
├── data/                          # Données et datasets
│   ├── benign.jsonl              # Événements bénins
│   ├── malicious.jsonl           # Événements malveillants
│   ├── features.csv              # Features extraites
│   ├── live_events.jsonl         # Événements temps réel
│   └── scenarios_run/            # Fichiers temporaires des scénarios
├── models/                        # Modèles entraînés (.pkl)
│   ├── isolationforest.pkl
│   ├── randomforest.pkl
│   └── xgboost.pkl
├── src/                          # Code source
│   ├── behavior_collector.py    # Collecteur d'événements
│   ├── dataset_builder.py       # Générateur de dataset
│   ├── features.py              # Feature engineering
│   ├── model_training.py        # Entraînement des modèles
│   ├── realtime_detector.py     # Interface Streamlit
│   ├── cli_detector.py          # Interface CLI
│   ├── explainability.py        # Explicabilité (SHAP/LIME)
│   └── scenarios/               # Scénarios malveillants simulés
│       ├── benign.py
│       ├── burst_files.py
│       ├── port_scan.py
│       ├── ransomware_like.py
│       ├── read_sensitive_dummy.py
│       └── cpu_bruteforce_sim.py
├── explanations/                 # Visualisations SHAP/LIME
├── Dockerfile                    # Image Docker
├── docker-compose.yml            # Orchestration Docker
├── requirements.txt              # Dépendances Python
├── requirements-optional.txt     # Dépendances optionnelles
└── README.md                     # Ce fichier
```

## 🤝 Contribution

Les contributions sont les bienvenues ! Pour contribuer :

1. Fork le projet
2. Créer une branche (`git checkout -b feature/amazing-feature`)
3. Commit les changements (`git commit -m 'Add amazing feature'`)
4. Push vers la branche (`git push origin feature/amazing-feature`)
5. Ouvrir une Pull Request

## 📝 License

Ce projet est sous licence MIT. Voir le fichier `LICENSE` pour plus de détails.

## 👥 Auteurs

- Projet académique - Détection comportementale via ML
- Durée : 3 semaines
- Objectif : Apprentissage et recherche en sécurité informatique

## 🎓 Ressources

### Documentation

- [scikit-learn](https://scikit-learn.org/) - Bibliothèque ML
- [XGBoost](https://xgboost.readthedocs.io/) - Gradient Boosting
- [SHAP](https://shap.readthedocs.io/) - Explicabilité des modèles
- [Streamlit](https://streamlit.io/) - Framework web pour data science

### Articles de référence

- Isolation Forest : [Liu et al., 2008](https://ieeexplore.ieee.org/document/4781136)
- SHAP : [Lundberg & Lee, 2017](https://arxiv.org/abs/1705.07874)
- Behavioral Malware Detection : [Ye et al., 2017](https://ieeexplore.ieee.org/document/7833088)

## 🙏 Remerciements

- psutil pour les métriques système
- watchdog pour la surveillance de fichiers
- scikit-learn et XGBoost pour les algorithmes ML
- Streamlit pour l'interface web

---

**⚠️ Avertissement** : Ce projet est à des fins éducatives uniquement. Ne l'utilisez pas pour détecter de vrais malwares sans validation approfondie. Les auteurs ne sont pas responsables de l'utilisation abusive de ce code.

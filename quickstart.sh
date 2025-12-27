#!/bin/bash
# Script de démarrage rapide pour Linux/Mac
# Détection comportementale de programmes suspects via ML

set -e

# Couleurs
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

echo -e "${BLUE}========================================${NC}"
echo -e "${BLUE}  DÉTECTION COMPORTEMENTALE - ML${NC}"
echo -e "${BLUE}  Quickstart Script${NC}"
echo -e "${BLUE}========================================${NC}\n"

# Fonction pour afficher des messages
info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

success() {
    echo -e "${GREEN}[✓]${NC} $1"
}

warning() {
    echo -e "${YELLOW}[⚠]${NC} $1"
}

error() {
    echo -e "${RED}[✗]${NC} $1"
}

# Vérifier Python
info "Vérification de Python..."
if ! command -v python3 &> /dev/null; then
    error "Python 3 n'est pas installé. Installez Python 3.10+ d'abord."
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
success "Python $PYTHON_VERSION trouvé"

# Créer un environnement virtuel
if [ ! -d ".venv" ]; then
    info "Création de l'environnement virtuel..."
    python3 -m venv .venv
    success "Environnement virtuel créé"
else
    info "Environnement virtuel déjà existant"
fi

# Activer l'environnement virtuel
info "Activation de l'environnement virtuel..."
source .venv/bin/activate

# Installer les dépendances
info "Installation des dépendances..."
pip install --upgrade pip > /dev/null 2>&1
pip install -r requirements.txt > /dev/null 2>&1
success "Dépendances installées"

# Créer les répertoires nécessaires
info "Création des répertoires..."
mkdir -p data/scenarios_run/benign
mkdir -p data/scenarios_run/malicious
mkdir -p models
mkdir -p explanations
mkdir -p logs
success "Répertoires créés"

# Menu interactif
echo -e "\n${GREEN}Que voulez-vous faire ?${NC}"
echo "1. Pipeline complet (Semaine 1 + 2 + 3)"
echo "2. Générer le dataset uniquement (Semaine 1)"
echo "3. Entraîner les modèles uniquement (Semaine 2)"
echo "4. Lancer la détection en temps réel (Semaine 3)"
echo "5. Interface CLI de détection"
echo "6. Explicabilité des modèles (SHAP/LIME)"
echo "7. Quitter"
echo ""
read -p "Votre choix (1-7): " choice

case $choice in
    1)
        info "Lancement du pipeline complet..."

        # Semaine 1
        echo -e "\n${BLUE}═══ SEMAINE 1: Génération du dataset ═══${NC}"
        python src/dataset_builder.py --benign 10000 --malicious 8000
        success "Dataset généré"

        # Semaine 2
        echo -e "\n${BLUE}═══ SEMAINE 2: Entraînement des modèles ═══${NC}"
        python src/model_training.py \
            --benign-jsonl data/benign.jsonl \
            --malicious-jsonl data/malicious.jsonl \
            --window-ms 10000 \
            --stride-ms 2000 \
            --export-csv data/features.csv \
            --save-models \
            --models-dir models
        success "Modèles entraînés et sauvegardés"

        # Semaine 3
        echo -e "\n${BLUE}═══ SEMAINE 3: Détection en temps réel ═══${NC}"
        info "Lancement de l'interface Streamlit..."
        info "Accédez à http://localhost:8501 dans votre navigateur"
        python src/realtime_detector.py
        ;;

    2)
        info "Génération du dataset..."
        python src/dataset_builder.py --benign 10000 --malicious 8000
        success "Dataset généré dans data/"
        ;;

    3)
        if [ ! -f "data/benign.jsonl" ] || [ ! -f "data/malicious.jsonl" ]; then
            error "Datasets manquants. Générez-les d'abord (option 2)."
            exit 1
        fi
        info "Entraînement des modèles..."
        python src/model_training.py \
            --benign-jsonl data/benign.jsonl \
            --malicious-jsonl data/malicious.jsonl \
            --window-ms 10000 \
            --stride-ms 2000 \
            --export-csv data/features.csv \
            --save-models \
            --models-dir models
        success "Modèles entraînés et sauvegardés dans models/"
        ;;

    4)
        if [ ! -f "models/isolationforest.pkl" ]; then
            warning "Aucun modèle trouvé. Entraînez d'abord un modèle (option 3)."
            exit 1
        fi
        info "Lancement de l'interface Streamlit..."
        info "Accédez à http://localhost:8501"
        python src/realtime_detector.py
        ;;

    5)
        if [ ! -f "models/isolationforest.pkl" ]; then
            error "Aucun modèle trouvé. Entraînez d'abord un modèle (option 3)."
            exit 1
        fi
        info "Lancement de l'interface CLI..."
        python src/cli_detector.py \
            --model models/isolationforest.pkl \
            --watch-dir . \
            --threshold 0.5 \
            --interval 2.0
        ;;

    6)
        if [ ! -f "models/randomforest.pkl" ]; then
            error "Modèle Random Forest non trouvé. Entraînez d'abord les modèles (option 3)."
            exit 1
        fi
        if [ ! -f "data/features.csv" ]; then
            error "Features CSV non trouvé. Entraînez d'abord les modèles (option 3)."
            exit 1
        fi

        # Installer les dépendances optionnelles si nécessaire
        info "Vérification des dépendances optionnelles..."
        pip install -r requirements-optional.txt > /dev/null 2>&1 || warning "Certaines dépendances optionnelles n'ont pas pu être installées"

        info "Génération des explications SHAP/LIME..."
        python src/explainability.py \
            --model models/randomforest.pkl \
            --features data/features.csv \
            --output-dir explanations
        success "Explications générées dans explanations/"
        ;;

    7)
        info "Au revoir !"
        exit 0
        ;;

    *)
        error "Choix invalide"
        exit 1
        ;;
esac

echo -e "\n${GREEN}═══════════════════════════════════════${NC}"
echo -e "${GREEN}  Terminé avec succès !${NC}"
echo -e "${GREEN}═══════════════════════════════════════${NC}"

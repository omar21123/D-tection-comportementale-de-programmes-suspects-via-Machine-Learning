# Script de démarrage rapide pour Windows PowerShell
# Détection comportementale de programmes suspects via ML

$ErrorActionPreference = "Stop"

# Couleurs (PowerShell)
function Write-Info {
    param([string]$message)
    Write-Host "[INFO] $message" -ForegroundColor Blue
}

function Write-Success {
    param([string]$message)
    Write-Host "[OK] $message" -ForegroundColor Green
}

function Write-Warning {
    param([string]$message)
    Write-Host "[WARN] $message" -ForegroundColor Yellow
}

function Write-CustomError {
    param([string]$message)
    Write-Host "[ERROR] $message" -ForegroundColor Red
}

function Write-Banner() {
    Write-Host "========================================" -ForegroundColor Cyan
    Write-Host "  DÉTECTION COMPORTEMENTALE - ML" -ForegroundColor Cyan
    Write-Host "  Quickstart Script (Windows)" -ForegroundColor Cyan
    Write-Host "========================================`n" -ForegroundColor Cyan
}

Write-Banner

# Vérifier Python
Write-Info "Vérification de Python..."
try {
    $pythonVersion = python --version 2>&1
    if ($pythonVersion -match "Python (\d+\.\d+)") {
        $version = $matches[1]
        if ([version]$version -lt [version]"3.10") {
            Write-CustomError "Python 3.10+ requis. Version actuelle: $version"
            exit 1
        }
        Write-Success "Python $version trouvé"
    }
} catch {
    Write-CustomError "Python n'est pas installé ou n'est pas dans le PATH"
    exit 1
}

# Créer un environnement virtuel
if (-Not (Test-Path ".venv")) {
    Write-Info "Création de l'environnement virtuel..."
    python -m venv .venv
    Write-Success "Environnement virtuel créé"
} else {
    Write-Info "Environnement virtuel déjà existant"
}

# Activer l'environnement virtuel
Write-Info "Activation de l'environnement virtuel..."
& .\.venv\Scripts\Activate.ps1

# Installer les dépendances
Write-Info "Installation des dépendances..."
python -m pip install --upgrade pip --quiet
python -m pip install -r requirements.txt --quiet
Write-Success "Dépendances installées"

# Créer les répertoires nécessaires
Write-Info "Création des répertoires..."
$directories = @(
    "data\scenarios_run\benign",
    "data\scenarios_run\malicious",
    "models",
    "explanations",
    "logs"
)

foreach ($dir in $directories) {
    if (-Not (Test-Path $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}
Write-Success "Répertoires créés"

# Menu interactif
Write-Host "`n" -NoNewline
Write-Host "Que voulez-vous faire ?" -ForegroundColor Green
Write-Host "1. Pipeline complet (Semaine 1 + 2 + 3)"
Write-Host "2. Générer le dataset uniquement (Semaine 1)"
Write-Host "3. Entraîner les modèles uniquement (Semaine 2)"
Write-Host "4. Lancer la détection en temps réel (Semaine 3)"
Write-Host "5. Interface CLI de détection"
Write-Host "6. Explicabilité des modèles (SHAP/LIME)"
Write-Host "7. Quitter"
Write-Host ""

$choice = Read-Host "Votre choix (1-7)"

switch ($choice) {
    "1" {
        Write-Info "Lancement du pipeline complet..."

        # Semaine 1
        Write-Host "`n═══ SEMAINE 1: Génération du dataset ═══" -ForegroundColor Blue
        python src\dataset_builder.py --benign 10000 --malicious 8000
        Write-Success "Dataset généré"

        # Semaine 2
        Write-Host "`n═══ SEMAINE 2: Entraînement des modèles ═══" -ForegroundColor Blue
        python src\model_training.py `
            --benign-jsonl data\benign.jsonl `
            --malicious-jsonl data\malicious.jsonl `
            --window-ms 10000 `
            --stride-ms 2000 `
            --export-csv data\features.csv `
            --save-models `
            --models-dir models
        Write-Success "Modèles entraînés et sauvegardés"

        # Semaine 3
        Write-Host "`n═══ SEMAINE 3: Détection en temps réel ═══" -ForegroundColor Blue
        Write-Info "Lancement de l'interface Streamlit..."
        Write-Info "Accédez à http://localhost:8501 dans votre navigateur"
        python src\realtime_detector.py
    }

    "2" {
        Write-Info "Génération du dataset..."
        python src\dataset_builder.py --benign 10000 --malicious 8000
        Write-Success "Dataset généré dans data\"
    }

    "3" {
        if (-Not ((Test-Path "data\benign.jsonl") -and (Test-Path "data\malicious.jsonl"))) {
            Write-CustomError "Datasets manquants. Générez-les d'abord (option 2)."
            exit 1
        }
        Write-Info "Entraînement des modèles..."
        python src\model_training.py `
            --benign-jsonl data\benign.jsonl `
            --malicious-jsonl data\malicious.jsonl `
            --window-ms 10000 `
            --stride-ms 2000 `
            --export-csv data\features.csv `
            --save-models `
            --models-dir models
        Write-Success "Modèles entraînés et sauvegardés dans models\"
    }

    "4" {
        if (-Not (Test-Path "models\isolationforest.pkl")) {
            Write-Warning "Aucun modèle trouvé. Entraînez d'abord un modèle (option 3)."
            exit 1
        }
        Write-Info "Lancement de l'interface Streamlit..."
        Write-Info "Accédez à http://localhost:8501"
        python src\realtime_detector.py
    }

    "5" {
        if (-Not (Test-Path "models\isolationforest.pkl")) {
            Write-CustomError "Aucun modèle trouvé. Entraînez d'abord un modèle (option 3)."
            exit 1
        }
        Write-Info "Lancement de l'interface CLI..."
        python src\cli_detector.py `
            --model models\isolationforest.pkl `
            --watch-dir . `
            --threshold 0.5 `
            --interval 2.0
    }

    "6" {
        if (-Not (Test-Path "models\randomforest.pkl")) {
            Write-CustomError "Modèle Random Forest non trouvé. Entraînez d'abord les modèles (option 3)."
            exit 1
        }
        if (-Not (Test-Path "data\features.csv")) {
            Write-CustomError "Features CSV non trouvé. Entraînez d'abord les modèles (option 3)."
            exit 1
        }

        # Installer les dépendances optionnelles si nécessaire
        Write-Info "Vérification des dépendances optionnelles..."
        try {
            python -m pip install -r requirements-optional.txt --quiet
        } catch {
            Write-Warning "Certaines dépendances optionnelles n'ont pas pu être installées"
        }

        Write-Info "Génération des explications SHAP/LIME..."
        python src\explainability.py `
            --model models\randomforest.pkl `
            --features data\features.csv `
            --output-dir explanations
        Write-Success "Explications générées dans explanations\"
    }

    "7" {
        Write-Info "Au revoir !"
        exit 0
    }

    default {
        Write-CustomError "Choix invalide"
        exit 1
    }
}

Write-Host "`n═══════════════════════════════════════" -ForegroundColor Green
Write-Host "  Terminé avec succès !" -ForegroundColor Green
Write-Host "═══════════════════════════════════════" -ForegroundColor Green

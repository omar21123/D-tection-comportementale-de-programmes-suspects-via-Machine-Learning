# Script pour lancer le projet complet avec Docker
# Détection comportementale via ML

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "  LANCEMENT DU PROJET AVEC DOCKER" -ForegroundColor Cyan
Write-Host "========================================`n" -ForegroundColor Cyan

# Vérifier que Docker est en cours d'exécution
Write-Host "[1/4] Verification de Docker..." -ForegroundColor Blue
$dockerInfo = docker info 2>&1
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Docker n'est pas en cours d'execution" -ForegroundColor Red
    Write-Host "Lancez Docker Desktop et attendez qu'il demarre completement." -ForegroundColor Yellow
    Write-Host "`nPuis reessayez ce script.`n" -ForegroundColor Yellow
    exit 1
}
Write-Host "[OK] Docker est en cours d'execution`n" -ForegroundColor Green

# Construire les images
Write-Host "[2/4] Construction des images Docker..." -ForegroundColor Blue
docker-compose build
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Echec de la construction des images" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Images construites`n" -ForegroundColor Green

# Générer le dataset
Write-Host "[3/4] Generation du dataset (cela peut prendre quelques minutes)..." -ForegroundColor Blue
docker-compose --profile tools run --rm dataset-generator
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Echec de la generation du dataset" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Dataset genere`n" -ForegroundColor Green

# Entraîner les modèles
Write-Host "[4/4] Entrainement des modeles..." -ForegroundColor Blue
docker-compose --profile tools run --rm model-trainer
if ($LASTEXITCODE -ne 0) {
    Write-Host "[ERROR] Echec de l'entrainement des modeles" -ForegroundColor Red
    exit 1
}
Write-Host "[OK] Modeles entraines`n" -ForegroundColor Green

# Lancer l'interface web
Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "  LANCEMENT DE L'INTERFACE WEB" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`nAccedez a: http://localhost:8501`n" -ForegroundColor Green
docker-compose up detector-ui

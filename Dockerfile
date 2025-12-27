# Dockerfile pour la détection comportementale de programmes suspects
FROM python:3.11-slim

# Métadonnées
LABEL maintainer="Behavioral Detection System"
LABEL description="Système de détection comportementale via Machine Learning"

# Variables d'environnement
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Répertoire de travail
WORKDIR /app

# Installation des dépendances système
RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    g++ \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Copier les fichiers de requirements
COPY requirements.txt .
COPY requirements-optional.txt .

# Installation des dépendances Python
RUN pip install --no-cache-dir -r requirements.txt

# Installation optionnelle des dépendances supplémentaires
RUN pip install --no-cache-dir -r requirements-optional.txt || true

# Copier le code source
COPY src/ ./src/
COPY data/ ./data/

# Créer les répertoires nécessaires
RUN mkdir -p data/scenarios_run/benign \
             data/scenarios_run/malicious \
             models \
             logs

# Exposer le port pour Streamlit
EXPOSE 8501

#Healthcheck
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD python -c "import psutil; exit(0)" || exit 1

# Point d'entrée par défaut (Streamlit)
CMD ["streamlit", "run", "src/realtime_detector.py", "--server.port=8501", "--server.address=0.0.0.0"]

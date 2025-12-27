# Guide de contribution

Merci de votre intérêt pour contribuer à ce projet ! Ce document vous guidera à travers le processus de contribution.

## 🎯 Objectif du projet

Ce projet est un système éducatif de détection comportementale de programmes suspects via Machine Learning. Il vise à :

- Enseigner les concepts de détection d'anomalies comportementales
- Démontrer l'utilisation de ML pour la sécurité informatique
- Fournir un framework complet et documenté pour la recherche

## 🔒 Règles de sécurité strictes

**IMPORTANT** : Ce projet a des règles de sécurité strictes :

1. ❌ **INTERDICTION ABSOLUE** d'inclure du vrai malware
2. ❌ **INTERDICTION** de techniques d'exploitation réelles
3. ✅ Tous les comportements suspects doivent être **simulés**
4. ✅ Le code doit être **éducatif et sûr**
5. ✅ Les scénarios doivent s'exécuter dans des **environnements isolés**

Toute contribution violant ces règles sera **immédiatement rejetée**.

## 🚀 Comment contribuer

### 1. Préparer votre environnement

```bash
# Fork le projet sur GitHub
# Cloner votre fork
git clone https://github.com/VOTRE_USERNAME/projet.git
cd projet

# Créer un environnement virtuel
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
# ou
.\.venv\Scripts\Activate.ps1  # Windows

# Installer les dépendances
pip install -r requirements.txt
pip install -r requirements-optional.txt
```

### 2. Créer une branche

```bash
git checkout -b feature/ma-nouvelle-fonctionnalite
# ou
git checkout -b fix/correction-bug
```

### 3. Types de contributions acceptées

#### 🆕 Nouvelles fonctionnalités

- Nouveaux scénarios malveillants **simulés** (toujours bénins)
- Nouvelles features pour le feature engineering
- Nouveaux modèles ML
- Améliorations de l'interface (CLI ou Streamlit)
- Optimisations de performance

#### 🐛 Corrections de bugs

- Corrections de bugs dans le code existant
- Améliorations de la gestion des erreurs
- Corrections de typos dans la documentation

#### 📚 Documentation

- Améliorations du README
- Ajout de tutoriels
- Traductions
- Commentaires de code

#### 🧪 Tests

- Ajout de tests unitaires
- Ajout de tests d'intégration
- Amélioration de la couverture de code

### 4. Standards de code

#### Style Python

Suivre PEP 8 :

```bash
# Installer les outils de formatage
pip install black flake8 isort

# Formater le code
black src/
isort src/

# Vérifier le style
flake8 src/
```

#### Conventions de nommage

- **Fichiers** : `snake_case.py`
- **Classes** : `PascalCase`
- **Fonctions/variables** : `snake_case`
- **Constantes** : `UPPER_CASE`

#### Documentation

Documenter toutes les fonctions avec des docstrings :

```python
def ma_fonction(param1: str, param2: int) -> bool:
    """
    Description courte de la fonction.

    Args:
        param1: Description du paramètre 1
        param2: Description du paramètre 2

    Returns:
        Description de la valeur de retour

    Raises:
        ValueError: Quand le paramètre est invalide
    """
    pass
```

### 5. Tester vos modifications

```bash
# Exécuter les tests (si disponibles)
pytest tests/ -v

# Tester manuellement
python src/dataset_builder.py --benign 100 --malicious 80
python src/model_training.py --save-models
```

### 6. Commiter vos changements

Utilisez des messages de commit clairs et descriptifs :

```bash
# Format recommandé
git commit -m "Type: Description courte

Description détaillée si nécessaire.

Fixes #123"
```

Types de commits :

- `feat:` Nouvelle fonctionnalité
- `fix:` Correction de bug
- `docs:` Documentation
- `style:` Formatage, pas de changement de code
- `refactor:` Refactorisation
- `test:` Ajout de tests
- `perf:` Amélioration de performance

Exemples :

```bash
git commit -m "feat: Ajout d'un nouveau scénario de scan DNS simulé"
git commit -m "fix: Correction du calcul de l'entropie dans features.py"
git commit -m "docs: Ajout d'exemples dans le README"
```

### 7. Soumettre une Pull Request

```bash
# Pousser votre branche
git push origin feature/ma-nouvelle-fonctionnalite
```

Ensuite, sur GitHub :

1. Créer une Pull Request depuis votre branche
2. Remplir le template de PR (si disponible)
3. Décrire clairement vos changements
4. Lier les issues concernées

#### Template de PR

```markdown
## Description

Brève description des changements

## Type de changement

- [ ] Nouvelle fonctionnalité
- [ ] Correction de bug
- [ ] Documentation
- [ ] Autre (préciser)

## Checklist

- [ ] Le code suit le style du projet
- [ ] J'ai testé mes changements
- [ ] J'ai mis à jour la documentation
- [ ] Mes commits ont des messages clairs
- [ ] Je confirme que mon code ne contient PAS de vrai malware

## Tests effectués

Décrire comment vous avez testé vos changements
```

## 🔍 Processus de revue

1. Un mainteneur examinera votre PR
2. Des changements peuvent être demandés
3. Une fois approuvée, votre PR sera mergée
4. Votre contribution sera créditée dans le projet

## 🎨 Idées de contribution

### Fonctionnalités souhaitées

- [ ] Scénario de backdoor simulé (connexion réseau suspecte)
- [ ] Scénario de cryptominer simulé (utilisation CPU élevée)
- [ ] Export des résultats en JSON/CSV
- [ ] Tableau de bord avec métriques en temps réel
- [ ] Intégration avec Elasticsearch/Kibana
- [ ] Support de seccomp pour isolation
- [ ] Tests automatisés complets
- [ ] CI/CD avec GitHub Actions

### Améliorations ML

- [ ] Ajout de LSTM pour détection séquentielle
- [ ] Feature selection automatique
- [ ] Hyperparameter tuning automatique
- [ ] Ensemble methods
- [ ] Détection de drift des données

### Documentation

- [ ] Tutoriel vidéo
- [ ] Articles de blog
- [ ] Traduction en anglais
- [ ] Exemples d'utilisation avancés

## ❓ Questions

Si vous avez des questions :

1. Consultez la [documentation](README.md)
2. Ouvrez une [issue](https://github.com/USER/REPO/issues)
3. Rejoignez les discussions

## 📜 Code of Conduct

- Soyez respectueux envers tous les contributeurs
- Acceptez les critiques constructives
- Concentrez-vous sur ce qui est meilleur pour le projet
- Respectez les règles de sécurité

## 🙏 Merci !

Merci de contribuer à ce projet éducatif. Votre aide est précieuse pour améliorer l'apprentissage de la sécurité informatique via ML !

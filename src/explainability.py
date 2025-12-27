"""
Module d'explicabilité pour les modèles de détection comportementale.

Ce module utilise SHAP (SHapley Additive exPlanations) et LIME (Local Interpretable
Model-agnostic Explanations) pour expliquer les prédictions des modèles ML.

Usage:
    python explainability.py --model models/randomforest.pkl \
                            --features data/features.csv \
                            --output-dir explanations/
"""

import argparse
import os
import pickle
import warnings
from typing import Dict, Any, Optional

import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')  # Backend non-interactif pour serveur
import matplotlib.pyplot as plt

warnings.filterwarnings('ignore')

# Imports optionnels
try:
    import shap
    SHAP_AVAILABLE = True
except ImportError:
    SHAP_AVAILABLE = False
    print("SHAP non disponible. Installez avec: pip install shap")

try:
    from lime import lime_tabular
    LIME_AVAILABLE = True
except ImportError:
    LIME_AVAILABLE = False
    print("LIME non disponible. Installez avec: pip install lime")


class ModelExplainer:
    """Classe pour expliquer les prédictions des modèles ML."""

    def __init__(self, model_path: str, features_csv: str, output_dir: str = "explanations"):
        """
        Initialise l'explicateur de modèles.

        Args:
            model_path: Chemin vers le modèle pickle
            features_csv: Chemin vers le CSV des features
            output_dir: Répertoire de sortie pour les visualisations
        """
        self.model_path = model_path
        self.features_csv = features_csv
        self.output_dir = output_dir
        self.model = None
        self.df = None
        self.feature_names = None

        os.makedirs(output_dir, exist_ok=True)

    def load_data(self):
        """Charge le modèle et les données."""
        print(f"Chargement du modèle: {self.model_path}")
        with open(self.model_path, "rb") as f:
            self.model = pickle.load(f)

        print(f"Chargement des features: {self.features_csv}")
        self.df = pd.read_csv(self.features_csv)

        # Séparer features et labels
        if "label" in self.df.columns:
            self.feature_names = [c for c in self.df.columns if c != "label"]
            self.X = self.df[self.feature_names].values
            self.y = self.df["label"].values
        else:
            self.feature_names = list(self.df.columns)
            self.X = self.df.values
            self.y = None

        print(f"Dataset chargé: {self.X.shape[0]} échantillons, {self.X.shape[1]} features")

    def explain_with_shap(self, sample_size: int = 100, max_display: int = 20):
        """
        Génère des explications SHAP pour le modèle.

        Args:
            sample_size: Nombre d'échantillons pour l'explication
            max_display: Nombre maximum de features à afficher
        """
        if not SHAP_AVAILABLE:
            print("SHAP n'est pas disponible. Installation: pip install shap")
            return

        print("\n" + "=" * 80)
        print("GÉNÉRATION DES EXPLICATIONS SHAP")
        print("=" * 80)

        # Échantillonnage pour accélérer le calcul
        n_samples = min(sample_size, len(self.X))
        sample_indices = np.random.choice(len(self.X), n_samples, replace=False)
        X_sample = self.X[sample_indices]

        try:
            # Choisir l'explicateur approprié selon le type de modèle
            model_type = type(self.model).__name__

            if "Tree" in model_type or "Forest" in model_type or "XGB" in model_type:
                print(f"Utilisation de TreeExplainer pour {model_type}")
                explainer = shap.TreeExplainer(self.model)
            else:
                print(f"Utilisation de KernelExplainer pour {model_type}")
                background = shap.sample(self.X, min(100, len(self.X)))
                explainer = shap.KernelExplainer(self.model.predict, background)

            # Calculer les valeurs SHAP
            print("Calcul des valeurs SHAP...")
            shap_values = explainer.shap_values(X_sample)

            # Pour les modèles binaires, prendre la classe positive
            if isinstance(shap_values, list) and len(shap_values) == 2:
                shap_values = shap_values[1]

            # 1) Summary Plot (importance globale)
            print("Génération du summary plot...")
            plt.figure(figsize=(12, 8))
            shap.summary_plot(
                shap_values,
                X_sample,
                feature_names=self.feature_names,
                max_display=max_display,
                show=False
            )
            plt.tight_layout()
            summary_path = os.path.join(self.output_dir, "shap_summary.png")
            plt.savefig(summary_path, dpi=300, bbox_inches='tight')
            plt.close()
            print(f"  ✓ Sauvegardé: {summary_path}")

            # 2) Bar Plot (importance moyenne)
            print("Génération du bar plot...")
            plt.figure(figsize=(12, 8))
            shap.summary_plot(
                shap_values,
                X_sample,
                feature_names=self.feature_names,
                max_display=max_display,
                plot_type="bar",
                show=False
            )
            plt.tight_layout()
            bar_path = os.path.join(self.output_dir, "shap_importance.png")
            plt.savefig(bar_path, dpi=300, bbox_inches='tight')
            plt.close()
            print(f"  ✓ Sauvegardé: {bar_path}")

            # 3) Dependence Plots pour les top features
            print("Génération des dependence plots...")
            mean_abs_shap = np.abs(shap_values).mean(axis=0)
            top_features_idx = np.argsort(mean_abs_shap)[-5:][::-1]

            for idx in top_features_idx:
                feature_name = self.feature_names[idx]
                plt.figure(figsize=(10, 6))
                shap.dependence_plot(
                    idx,
                    shap_values,
                    X_sample,
                    feature_names=self.feature_names,
                    show=False
                )
                plt.tight_layout()
                dep_path = os.path.join(
                    self.output_dir,
                    f"shap_dependence_{feature_name.replace('/', '_')}.png"
                )
                plt.savefig(dep_path, dpi=300, bbox_inches='tight')
                plt.close()
                print(f"  ✓ Sauvegardé: {dep_path}")

            # Sauvegarder les valeurs SHAP en CSV
            shap_df = pd.DataFrame(shap_values, columns=self.feature_names)
            shap_csv = os.path.join(self.output_dir, "shap_values.csv")
            shap_df.to_csv(shap_csv, index=False)
            print(f"  ✓ Valeurs SHAP sauvegardées: {shap_csv}")

            print("\n✓ Explications SHAP générées avec succès")

        except Exception as e:
            print(f"Erreur lors de la génération des explications SHAP: {e}")

    def explain_with_lime(self, n_samples: int = 5, n_features: int = 10):
        """
        Génère des explications LIME pour des échantillons individuels.

        Args:
            n_samples: Nombre d'échantillons à expliquer
            n_features: Nombre de features à montrer dans l'explication
        """
        if not LIME_AVAILABLE:
            print("LIME n'est pas disponible. Installation: pip install lime")
            return

        print("\n" + "=" * 80)
        print("GÉNÉRATION DES EXPLICATIONS LIME")
        print("=" * 80)

        try:
            # Créer l'explicateur LIME
            if self.y is not None:
                class_names = ["Bénin", "Malveillant"]
                mode = "classification"
            else:
                class_names = None
                mode = "regression"

            explainer = lime_tabular.LimeTabularExplainer(
                self.X,
                feature_names=self.feature_names,
                class_names=class_names,
                mode=mode,
                discretize_continuous=True
            )

            # Sélectionner des échantillons à expliquer (malveillants si possible)
            if self.y is not None:
                # Prendre quelques exemples malveillants et bénins
                malicious_idx = np.where(self.y == 1)[0]
                benign_idx = np.where(self.y == 0)[0]

                n_mal = min(n_samples // 2, len(malicious_idx))
                n_ben = min(n_samples - n_mal, len(benign_idx))

                sample_indices = np.concatenate([
                    np.random.choice(malicious_idx, n_mal, replace=False),
                    np.random.choice(benign_idx, n_ben, replace=False)
                ])
            else:
                sample_indices = np.random.choice(len(self.X), n_samples, replace=False)

            # Générer des explications pour chaque échantillon
            for i, idx in enumerate(sample_indices):
                print(f"\nExplication LIME pour l'échantillon {i+1}/{len(sample_indices)} (index {idx})...")

                # Prédiction du modèle
                if hasattr(self.model, "predict_proba"):
                    predict_fn = self.model.predict_proba
                else:
                    predict_fn = self.model.predict

                # Générer l'explication
                exp = explainer.explain_instance(
                    self.X[idx],
                    predict_fn,
                    num_features=n_features
                )

                # Sauvegarder la visualisation
                label = f"malveillant (label={self.y[idx]})" if self.y is not None and self.y[idx] == 1 else "bénin (label=0)"
                fig = exp.as_pyplot_figure()
                plt.title(f"Explication LIME - Échantillon {idx} ({label})")
                plt.tight_layout()
                lime_path = os.path.join(self.output_dir, f"lime_sample_{idx}.png")
                plt.savefig(lime_path, dpi=300, bbox_inches='tight')
                plt.close()
                print(f"  ✓ Sauvegardé: {lime_path}")

                # Sauvegarder l'explication en texte
                explanation_txt = os.path.join(self.output_dir, f"lime_sample_{idx}.txt")
                with open(explanation_txt, "w") as f:
                    f.write(f"Explication LIME pour l'échantillon {idx}\n")
                    f.write(f"Label: {label}\n\n")
                    f.write("Features importantes:\n")
                    for feature, weight in exp.as_list():
                        f.write(f"  {feature}: {weight:.4f}\n")
                print(f"  ✓ Sauvegardé: {explanation_txt}")

            print("\n✓ Explications LIME générées avec succès")

        except Exception as e:
            print(f"Erreur lors de la génération des explications LIME: {e}")

    def run(self, use_shap: bool = True, use_lime: bool = True):
        """
        Exécute le pipeline complet d'explicabilité.

        Args:
            use_shap: Utiliser SHAP
            use_lime: Utiliser LIME
        """
        print("\n" + "=" * 80)
        print("EXPLICABILITÉ DES MODÈLES - DÉTECTION COMPORTEMENTALE")
        print("=" * 80)

        self.load_data()

        if use_shap and SHAP_AVAILABLE:
            self.explain_with_shap()

        if use_lime and LIME_AVAILABLE:
            self.explain_with_lime()

        print("\n" + "=" * 80)
        print(f"EXPLICATIONS SAUVEGARDÉES DANS: {self.output_dir}")
        print("=" * 80)


def main():
    """Fonction principale."""
    parser = argparse.ArgumentParser(
        description="Génération d'explications pour les modèles de détection comportementale"
    )

    parser.add_argument(
        "--model",
        required=True,
        help="Chemin vers le modèle pickle entraîné"
    )
    parser.add_argument(
        "--features",
        required=True,
        help="Chemin vers le fichier CSV des features"
    )
    parser.add_argument(
        "--output-dir",
        default="explanations",
        help="Répertoire de sortie pour les explications (défaut: explanations/)"
    )
    parser.add_argument(
        "--no-shap",
        action="store_true",
        help="Désactiver les explications SHAP"
    )
    parser.add_argument(
        "--no-lime",
        action="store_true",
        help="Désactiver les explications LIME"
    )
    parser.add_argument(
        "--shap-samples",
        type=int,
        default=100,
        help="Nombre d'échantillons pour SHAP (défaut: 100)"
    )
    parser.add_argument(
        "--lime-samples",
        type=int,
        default=5,
        help="Nombre d'échantillons pour LIME (défaut: 5)"
    )

    args = parser.parse_args()

    if not os.path.exists(args.model):
        print(f"Erreur: Le modèle n'existe pas: {args.model}")
        return

    if not os.path.exists(args.features):
        print(f"Erreur: Le fichier de features n'existe pas: {args.features}")
        return

    explainer = ModelExplainer(args.model, args.features, args.output_dir)
    explainer.run(use_shap=not args.no_shap, use_lime=not args.no_lime)


if __name__ == "__main__":
    main()

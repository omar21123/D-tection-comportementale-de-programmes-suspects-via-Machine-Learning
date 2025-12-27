"""
Module d'entraînement et d'évaluation des modèles ML pour la détection comportementale.

Ce script extrait des features à partir d'événements bénins et malveillants,
entraîne et compare plusieurs modèles (supervisés et non supervisés),
puis exporte les features en CSV pour analyse ultérieure.

Modèles évalués:
- Non supervisés: Isolation Forest, One-Class SVM, LOF (novelty)
- Supervisés: Random Forest, XGBoost

Usage:
    python model_training.py --benign-jsonl data/benign.jsonl \
                             --malicious-jsonl data/malicious.jsonl \
                             --window-ms 10000 \
                             --stride-ms 2000 \
                             --export-csv data/features.csv
"""

import argparse
import os
import pickle
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import roc_auc_score, classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.neighbors import LocalOutlierFactor
from sklearn.svm import OneClassSVM

from features import load_events, windows_to_features


def build_feature_frame(
    benign_jsonl: str,
    malicious_jsonl: str,
    window_ms: int = 10_000,
    stride_ms: int = 2_000
) -> pd.DataFrame:
    """
    Construit un DataFrame de features avec labels à partir des fichiers JSONL.

    Args:
        benign_jsonl: Chemin vers le fichier JSONL des événements bénins
        malicious_jsonl: Chemin vers le fichier JSONL des événements malveillants
        window_ms: Durée de la fenêtre glissante en millisecondes
        stride_ms: Pas entre fenêtres en millisecondes

    Returns:
        DataFrame avec features et colonne 'label' (0=bénin, 1=malveillant)
    """
    b_events = load_events(benign_jsonl)
    m_events = load_events(malicious_jsonl)

    b_feats = windows_to_features(b_events, window_ms=window_ms, stride_ms=stride_ms)
    m_feats = windows_to_features(m_events, window_ms=window_ms, stride_ms=stride_ms)

    for f in b_feats:
        f["label"] = 0
    for f in m_feats:
        f["label"] = 1

    df = pd.DataFrame(b_feats + m_feats)
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df


def eval_unsupervised(
    X_train: np.ndarray,
    X_test: np.ndarray,
    y_test: np.ndarray
) -> Tuple[List[Tuple[str, float]], Dict]:
    """
    Évalue les modèles non supervisés (détection d'anomalies).

    Entraîne uniquement sur des données bénignes, puis score les anomalies
    sur un mélange de données bénignes et malveillantes.

    Args:
        X_train: Features d'entraînement (bénignes uniquement)
        X_test: Features de test (mélange bénin/malveillant)
        y_test: Labels de test (0=bénin, 1=malveillant)

    Returns:
        Tuple de (résultats AUC, dictionnaire des modèles entraînés)
    """
    results = []

    # Isolation Forest
    print("  Entraînement Isolation Forest...")
    iso = IsolationForest(n_estimators=200, contamination=0.1, random_state=42, n_jobs=-1)
    iso.fit(X_train)
    iso_scores = -iso.decision_function(X_test)
    iso_auc = roc_auc_score(y_test, iso_scores)
    results.append(("IsolationForest", iso_auc))

    # One-Class SVM
    print("  Entraînement One-Class SVM...")
    oc = OneClassSVM(kernel="rbf", gamma="scale", nu=0.05)
    oc.fit(X_train)
    oc_scores = -oc.decision_function(X_test)
    oc_auc = roc_auc_score(y_test, oc_scores)
    results.append(("OneClassSVM", oc_auc))

    # LOF avec novelty
    print("  Entraînement LOF (novelty)...")
    lof = LocalOutlierFactor(n_neighbors=35, novelty=True, n_jobs=-1)
    lof.fit(X_train)
    lof_scores = -lof.score_samples(X_test)
    lof_auc = roc_auc_score(y_test, lof_scores)
    results.append(("LOF(novelty)", lof_auc))

    return results, {
        "IsolationForest": iso,
        "OneClassSVM": oc,
        "LOF(novelty)": lof,
    }


def eval_supervised(X: np.ndarray, y: np.ndarray) -> Dict:
    """
    Évalue les modèles supervisés (classification binaire).

    Args:
        X: Features complètes
        y: Labels (0=bénin, 1=malveillant)

    Returns:
        Dictionnaire avec résultats (AUC, rapport de classification, modèles)
    """
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.35, random_state=42, stratify=y
    )

    # RandomForest
    print("  Entraînement Random Forest...")
    rf = RandomForestClassifier(
        n_estimators=300,
        max_depth=None,
        random_state=42,
        n_jobs=-1
    )
    rf.fit(X_train, y_train)
    rf_proba = rf.predict_proba(X_test)[:, 1]
    rf_auc = roc_auc_score(y_test, rf_proba)
    rf_pred = (rf_proba >= 0.5).astype(int)
    rf_report = classification_report(y_test, rf_pred, digits=3)
    rf_cm = confusion_matrix(y_test, rf_pred)

    # XGBoost
    print("  Entraînement XGBoost...")
    xgb_model = None
    try:
        from xgboost import XGBClassifier
        xgb = XGBClassifier(
            n_estimators=400,
            max_depth=6,
            learning_rate=0.05,
            subsample=0.9,
            colsample_bytree=0.9,
            reg_lambda=1.0,
            random_state=42,
            n_jobs=-1,
            eval_metric='logloss'
        )
        xgb.fit(X_train, y_train)
        xgb_proba = xgb.predict_proba(X_test)[:, 1]
        xgb_auc = roc_auc_score(y_test, xgb_proba)
        xgb_pred = (xgb_proba >= 0.5).astype(int)
        xgb_report = classification_report(y_test, xgb_pred, digits=3)
        xgb_cm = confusion_matrix(y_test, xgb_pred)
        xgb_model = xgb
    except Exception as e:
        xgb_auc = float("nan")
        xgb_report = f"XGBoost non disponible: {e}"
        xgb_cm = None

    return {
        "RandomForest": {
            "auc": rf_auc,
            "report": rf_report,
            "confusion_matrix": rf_cm,
            "model": rf
        },
        "XGBoost": {
            "auc": xgb_auc,
            "report": xgb_report,
            "confusion_matrix": xgb_cm,
            "model": xgb_model
        },
    }


def benign_false_positive_rate(model, X_benign: np.ndarray, percentile: float = 95) -> float:
    """
    Calcule le taux de faux positifs sur des fenêtres bénignes.

    Args:
        model: Modèle de détection d'anomalies entraîné
        X_benign: Features de données bénignes
        percentile: Percentile pour le seuil d'anomalie

    Returns:
        Taux de faux positifs (proportion de fenêtres bénignes détectées comme anomalies)
    """
    try:
        if hasattr(model, "decision_function"):
            scores = -model.decision_function(X_benign)
        elif hasattr(model, "score_samples"):
            scores = -model.score_samples(X_benign)
        else:
            return float("nan")
        thresh = np.percentile(scores, percentile)
        fp_rate = float((scores >= thresh).mean())
        return fp_rate
    except Exception:
        return float("nan")


def save_models(models_dict: Dict, output_dir: str = "models"):
    """
    Sauvegarde les modèles entraînés dans des fichiers pickle.

    Args:
        models_dict: Dictionnaire de modèles à sauvegarder
        output_dir: Répertoire de sortie pour les modèles
    """
    os.makedirs(output_dir, exist_ok=True)
    for name, model in models_dict.items():
        if model is not None:
            filepath = os.path.join(output_dir, f"{name.lower().replace(' ', '_').replace('(', '').replace(')', '')}.pkl")
            with open(filepath, "wb") as f:
                pickle.dump(model, f)
            print(f"  Modèle sauvegardé: {filepath}")


def main():
    """Fonction principale orchestrant le pipeline complet."""
    parser = argparse.ArgumentParser(
        description="Feature engineering et entraînement de modèles pour détection comportementale"
    )
    parser.add_argument(
        "--benign-jsonl",
        default="data/benign.jsonl",
        help="Chemin vers le fichier JSONL des événements bénins"
    )
    parser.add_argument(
        "--malicious-jsonl",
        default="data/malicious.jsonl",
        help="Chemin vers le fichier JSONL des événements malveillants"
    )
    parser.add_argument(
        "--window-ms",
        type=int,
        default=10_000,
        help="Durée de la fenêtre glissante en millisecondes (défaut: 10000)"
    )
    parser.add_argument(
        "--stride-ms",
        type=int,
        default=2_000,
        help="Pas entre fenêtres en millisecondes (défaut: 2000)"
    )
    parser.add_argument(
        "--export-csv",
        default="data/features.csv",
        help="Chemin de sortie du fichier CSV des features"
    )
    parser.add_argument(
        "--save-models",
        action="store_true",
        help="Sauvegarder les modèles entraînés dans le dossier models/"
    )
    parser.add_argument(
        "--models-dir",
        default="models",
        help="Répertoire de sauvegarde des modèles (défaut: models/)"
    )
    args = parser.parse_args()

    print("=" * 80)
    print("DÉTECTION COMPORTEMENTALE - ENTRAÎNEMENT DES MODÈLES")
    print("=" * 80)

    # 1) Construction du DataFrame de features
    print("\n[1/4] Construction du jeu de caractéristiques...")
    print(f"  Fichier bénin: {args.benign_jsonl}")
    print(f"  Fichier malveillant: {args.malicious_jsonl}")
    print(f"  Fenêtre: {args.window_ms}ms, Stride: {args.stride_ms}ms")

    df = build_feature_frame(
        args.benign_jsonl,
        args.malicious_jsonl,
        window_ms=args.window_ms,
        stride_ms=args.stride_ms
    )

    os.makedirs(os.path.dirname(args.export_csv) or ".", exist_ok=True)
    df.to_csv(args.export_csv, index=False)

    df_b = df[df["label"] == 0]
    df_m = df[df["label"] == 1]

    print(f"  ✓ Features exportées: {args.export_csv}")
    print(f"  ✓ Total fenêtres: {len(df)} (Bénignes: {len(df_b)}, Malveillantes: {len(df_m)})")
    print(f"  ✓ Nombre de features: {len([c for c in df.columns if c != 'label'])}")

    # 2) Préparation des données
    feature_cols = [c for c in df.columns if c != "label"]
    X_b = df_b[feature_cols].values
    X_m = df_m[feature_cols].values
    X_train_unsup = X_b
    X_test_unsup = np.vstack([X_b, X_m])
    y_test_unsup = np.concatenate([np.zeros(len(X_b)), np.ones(len(X_m))])

    # 3) Évaluation non supervisée
    print("\n[2/4] Évaluation des modèles non supervisés (détection d'anomalies)...")
    unsup_results, unsup_models = eval_unsupervised(X_train_unsup, X_test_unsup, y_test_unsup)

    print("\n  Résultats AUC (plus haut = meilleur):")
    for name, auc in unsup_results:
        print(f"    • {name:20s}: AUC = {auc:.3f}")

    print("\n  Taux de faux positifs sur fenêtres bénignes (plus bas = meilleur):")
    for name, model in unsup_models.items():
        fp = benign_false_positive_rate(model, X_b)
        print(f"    • {name:20s}: FP rate = {fp:.3f}")

    # 4) Évaluation supervisée
    print("\n[3/4] Évaluation des modèles supervisés (classification)...")
    X_all = df[feature_cols].values
    y_all = df["label"].values.astype(int)
    sup_results = eval_supervised(X_all, y_all)

    print("\n  Résultats de classification:")
    for name, res in sup_results.items():
        print(f"\n  • {name}:")
        print(f"      AUC = {res['auc']:.3f}")
        if isinstance(res['report'], str) and not res['report'].startswith("XGBoost"):
            print(f"\n{res['report']}")
        elif not isinstance(res['report'], str):
            print(f"\n{res['report']}")
        else:
            print(f"      {res['report']}")

    # 5) Sauvegarde des modèles
    if args.save_models:
        print(f"\n[4/4] Sauvegarde des modèles dans {args.models_dir}/...")
        all_models = {**unsup_models}
        for name, res in sup_results.items():
            if res.get('model') is not None:
                all_models[name] = res['model']
        save_models(all_models, args.models_dir)
    else:
        print("\n[4/4] Sauvegarde des modèles ignorée (utilisez --save-models pour activer)")

    print("\n" + "=" * 80)
    print("ENTRAÎNEMENT TERMINÉ")
    print("=" * 80)


if __name__ == "__main__":
    main()

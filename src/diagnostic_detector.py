#!/usr/bin/env python3
"""
Script de diagnostic pour comprendre pourquoi les alertes ne se déclenchent pas.
Affiche en temps réel les scores, seuils, et features principales.
"""

import argparse
import json
import os
import pickle
import time
from typing import List, Dict, Any

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest

from features import windows_to_features


def load_events_tail(path: str, max_lines: int = 50000) -> List[Dict[str, Any]]:
    """Charge les derniers événements du fichier JSONL."""
    if not os.path.exists(path):
        return []
    evs = []
    with open(path, "r", encoding="utf-8") as f:
        for i, line in enumerate(f):
            if i >= max_lines:
                break
            line = line.strip()
            if not line:
                continue
            try:
                evs.append(json.loads(line))
            except Exception:
                continue
    evs.sort(key=lambda e: int(e.get("ts_ms", 0)))
    return evs


def events_to_df(events: List[Dict[str, Any]], window_ms: int, stride_ms: int) -> pd.DataFrame:
    """Convertit les événements en DataFrame de features."""
    feats = windows_to_features(events, window_ms=window_ms, stride_ms=stride_ms)
    df = pd.DataFrame(feats)
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df


def train_or_load_model(model_path: str, df: pd.DataFrame, contamination: float = 0.1):
    """Entraîne ou charge le modèle Isolation Forest."""
    if os.path.exists(model_path):
        print(f"[DIAGNOSTIC] Chargement du modèle existant: {model_path}")
        with open(model_path, "rb") as f:
            return pickle.load(f)
    else:
        print(f"[DIAGNOSTIC] Entraînement d'un nouveau modèle Isolation Forest...")
        feature_cols = [c for c in df.columns if c != "label"]
        X = df[feature_cols].values
        model = IsolationForest(n_estimators=200, contamination=contamination, random_state=42)
        model.fit(X)
        print(f"[DIAGNOSTIC] Modèle entraîné sur {len(df)} fenêtres avec {len(feature_cols)} features")
        return model


def analyze_window(df: pd.DataFrame, model, percentile: float = 95, min_floor: float = 0.15, margin: float = 0.05):
    """Analyse la dernière fenêtre et affiche les détails."""
    if df.empty:
        print("[DIAGNOSTIC] Aucune fenêtre disponible")
        return

    feature_cols = [c for c in df.columns if c != "label"]
    X = df[feature_cols].values
    x_last = X[-1:].copy()

    # Calcul des scores
    scores = -model.decision_function(X)
    s_last = float(-model.decision_function(x_last)[0])

    # Calcul du seuil dynamique
    pos = scores[scores > 0]
    if pos.size >= 5:
        thresh_calc = float(np.percentile(pos, percentile))
    else:
        mu = float(np.mean(scores))
        sd = float(np.std(scores))
        thresh_calc = float(mu + 2.0 * sd)

    safety_floor = 0.05
    thresh_base = max(float(safety_floor), float(min_floor), float(thresh_calc))
    thresh = float(thresh_base) + float(margin)

    alert = bool(s_last >= thresh)

    # Affichage des résultats
    print("\n" + "=" * 80)
    print(f"[DIAGNOSTIC] Analyse de la fenêtre {len(df)}/{len(df)}")
    print("=" * 80)
    print(f"📊 SCORE ACTUEL       : {s_last:.4f}")
    print(f"🎯 SEUIL DYNAMIQUE    : {thresh:.4f}")
    print(f"   ├─ Percentile {percentile}%  : {thresh_calc:.4f}")
    print(f"   ├─ Marge           : {margin:.4f}")
    print(f"   └─ Plancher sécurité: {safety_floor:.4f}")
    print(f"📈 DELTA (score-seuil): {s_last - thresh:+.4f}")
    print(f"🚨 ALERTE             : {'✅ OUI' if alert else '❌ NON'}")
    print()
    print(f"📉 Stats des scores (toutes fenêtres):")
    print(f"   ├─ Moyenne: {np.mean(scores):.4f}")
    print(f"   ├─ Std    : {np.std(scores):.4f}")
    print(f"   ├─ Min    : {np.min(scores):.4f}")
    print(f"   └─ Max    : {np.max(scores):.4f}")
    print()

    # Affichage des features les plus importantes de la dernière fenêtre
    last_window = df.iloc[-1][feature_cols]
    top_features = last_window.nlargest(10)
    print(f"🔍 Top 10 features actives (dernière fenêtre):")
    for feat, val in top_features.items():
        print(f"   ├─ {feat:25s}: {val:10.2f}")

    # Détection de features suspects spécifiques
    print()
    print(f"🔎 Features suspects spécifiques:")
    suspicious = []
    if last_window.get("sensitive_reads", 0) > 0:
        suspicious.append(f"   ⚠️  sensitive_reads: {last_window['sensitive_reads']:.0f}")
    if last_window.get("file_modify", 0) > 50:
        suspicious.append(f"   ⚠️  file_modify: {last_window['file_modify']:.0f} (haute fréquence)")
    if last_window.get("files_per_sec", 0) > 10:
        suspicious.append(f"   ⚠️  files_per_sec: {last_window['files_per_sec']:.1f} (burst)")
    if last_window.get("burstiness_cv", 0) > 1.0:
        suspicious.append(f"   ⚠️  burstiness_cv: {last_window['burstiness_cv']:.2f} (éclatement)")
    if last_window.get("proc_io_read_rate", 0) > 1_000_000:
        suspicious.append(f"   ⚠️  proc_io_read_rate: {last_window['proc_io_read_rate']/1e6:.2f} MB/s")
    if last_window.get("suspicious_io_max", 0) > 0:
        suspicious.append(f"   ⚠️  suspicious_io_max: {last_window['suspicious_io_max']:.0f}")

    if suspicious:
        for s in suspicious:
            print(s)
    else:
        print("   ✅ Aucun comportement suspect détecté dans les features")

    print("=" * 80 + "\n")


def main():
    parser = argparse.ArgumentParser(description="Diagnostic du détecteur en temps réel")
    parser.add_argument("--events", default="data/live_events.jsonl", help="Fichier événements JSONL")
    parser.add_argument("--model", default="models/isolationforest.pkl", help="Modèle Isolation Forest")
    parser.add_argument("--window-ms", type=int, default=10000, help="Fenêtre en ms")
    parser.add_argument("--stride-ms", type=int, default=2000, help="Stride en ms")
    parser.add_argument("--interval-s", type=float, default=3.0, help="Intervalle de rafraîchissement en secondes")
    parser.add_argument("--contamination", type=float, default=0.1, help="Contamination du modèle")
    parser.add_argument("--percentile", type=float, default=95, help="Percentile pour le seuil")
    parser.add_argument("--min-floor", type=float, default=0.15, help="Seuil minimum")
    parser.add_argument("--margin", type=float, default=0.05, help="Marge du seuil")
    args = parser.parse_args()

    print(f"\n{'=' * 80}")
    print(f"🔬 DIAGNOSTIC DU DÉTECTEUR COMPORTEMENTAL")
    print(f"{'=' * 80}")
    print(f"📁 Événements : {args.events}")
    print(f"🤖 Modèle     : {args.model}")
    print(f"⏱️  Fenêtre    : {args.window_ms} ms (stride: {args.stride_ms} ms)")
    print(f"🔄 Intervalle : {args.interval_s}s")
    print(f"{'=' * 80}\n")

    model = None
    iteration = 0

    try:
        while True:
            iteration += 1
            print(f"\n🔄 Itération #{iteration} - {time.strftime('%H:%M:%S')}")

            # Chargement des événements
            events = load_events_tail(args.events, max_lines=50000)
            if not events:
                print("[DIAGNOSTIC] Aucun événement trouvé. En attente...")
                time.sleep(args.interval_s)
                continue

            print(f"[DIAGNOSTIC] {len(events)} événements chargés")

            # Extraction des features
            df = events_to_df(events, window_ms=args.window_ms, stride_ms=args.stride_ms)
            if df.empty:
                print("[DIAGNOSTIC] Aucune fenêtre complète. En attente...")
                time.sleep(args.interval_s)
                continue

            print(f"[DIAGNOSTIC] {len(df)} fenêtres extraites avec {len(df.columns)} features")

            # Entraînement/Chargement du modèle
            if model is None:
                model = train_or_load_model(args.model, df, contamination=args.contamination)

            # Analyse de la dernière fenêtre
            analyze_window(df, model, percentile=args.percentile, min_floor=args.min_floor, margin=args.margin)

            time.sleep(args.interval_s)

    except KeyboardInterrupt:
        print("\n\n[DIAGNOSTIC] Arrêt du diagnostic.")


if __name__ == "__main__":
    main()

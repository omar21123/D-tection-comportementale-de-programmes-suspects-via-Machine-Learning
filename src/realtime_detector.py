import os
import time
import threading
import json
from typing import List, Dict, Any

import numpy as np
import pandas as pd
import streamlit as st
from sklearn.ensemble import IsolationForest, RandomForestClassifier

from behavior_collector import BehaviorCollector
from features import load_events, windows_to_features


def _events_to_df(events: List[Dict[str, Any]], window_ms: int, stride_ms: int) -> pd.DataFrame:
    feats = windows_to_features(events, window_ms=window_ms, stride_ms=stride_ms)
    df = pd.DataFrame(feats)
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    return df


def _train_iso(X: np.ndarray, contamination: float = 0.1) -> IsolationForest:
    iso = IsolationForest(n_estimators=200, contamination=contamination, random_state=42)
    iso.fit(X)
    return iso


def _train_rf(X: np.ndarray, y: np.ndarray) -> RandomForestClassifier:
    rf = RandomForestClassifier(n_estimators=300, random_state=42, n_jobs=-1)
    rf.fit(X, y)
    return rf


def _load_jsonl_tail(path: str, max_lines: int = 200000) -> List[Dict[str, Any]]:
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


def _ensure_session_defaults():
    if "collector" not in st.session_state:
        st.session_state.collector = None
    if "model_iso" not in st.session_state:
        st.session_state.model_iso = None
    if "model_rf" not in st.session_state:
        st.session_state.model_rf = None
    if "last_train_time" not in st.session_state:
        st.session_state.last_train_time = 0.0


def _start_collector(output_path: str, watch_dir: str, interval_ms: int) -> BehaviorCollector:
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    os.makedirs(watch_dir, exist_ok=True)
    c = BehaviorCollector(output_path=output_path, watch_dirs=[watch_dir], interval_ms=interval_ms)
    c.start()
    return c


def _stop_collector():
    c = st.session_state.collector
    if c is not None:
        try:
            c.stop()
        except Exception:
            pass
    st.session_state.collector = None


def _fit_models_if_needed(df: pd.DataFrame, mode: str, contamination: float, label_column: str = "label"):
    now = time.time()
    if df is None or df.empty:
        return
    feature_cols = [c for c in df.columns if c != label_column]
    if not feature_cols:
        return
    if mode == "Unsupervised":
        if st.session_state.model_iso is None or now - st.session_state.last_train_time > 30.0:
            X = df[feature_cols].values
            if X.shape[0] < 1 or X.shape[1] < 1:
                return
            st.session_state.model_iso = _train_iso(X, contamination=contamination)
            st.session_state.last_train_time = now
    else:
        if st.session_state.model_rf is None or now - st.session_state.last_train_time > 30.0:
            if label_column in df.columns:
                X = df[feature_cols].values
                y = df[label_column].values.astype(int)
                if X.shape[0] < 1 or X.shape[1] < 1:
                    return
                st.session_state.model_rf = _train_rf(X, y)
                st.session_state.last_train_time = now


def _score_last_window(df: pd.DataFrame, mode: str, percentile: float, label_column: str = "label"):
    if df.empty:
        return None, None, None
    feature_cols = [c for c in df.columns if c != label_column]
    if not feature_cols:
        return None, None, None
    X = df[feature_cols].values
    x_last = X[-1:].copy()
    if mode == "Unsupervised":
        m = st.session_state.model_iso
        if m is None:
            return None, None, None
        scores = -m.decision_function(X)
        thresh = float(np.percentile(scores, percentile))
        s_last = float(-m.decision_function(x_last)[0])
        alert = bool(s_last >= thresh)
        return s_last, thresh, alert
    else:
        m = st.session_state.model_rf
        if m is None:
            return None, None, None
        proba = float(m.predict_proba(x_last)[0, 1])
        thresh = 0.5
        alert = bool(proba >= thresh)
        return proba, thresh, alert


def main():
    _ensure_session_defaults()
    st.set_page_config(page_title="Realtime Detector", layout="wide")

    st.sidebar.header("Paramètres")
    output_path = st.sidebar.text_input("Fichier événements JSONL", value="data/live_events.jsonl")
    watch_dir = st.sidebar.text_input("Répertoire à surveiller", value="data/scenarios_run/live")
    interval_ms = st.sidebar.number_input("Intervalle ms", min_value=50, max_value=2000, value=500, step=50)
    window_ms = st.sidebar.number_input("Fenêtre ms", min_value=1000, max_value=60000, value=10000, step=500)
    stride_ms = st.sidebar.number_input("Stride ms", min_value=200, max_value=10000, value=2000, step=200)
    mode = st.sidebar.selectbox("Mode", options=["Unsupervised", "Supervised"], index=0)
    contamination = st.sidebar.slider("Contamination (unsup)", min_value=0.01, max_value=0.5, value=0.1, step=0.01)
    percentile = st.sidebar.slider("Seuil percentile (unsup)", min_value=80, max_value=99, value=95, step=1)
    autorefresh_ms = st.sidebar.slider("Auto-refresh ms", min_value=1000, max_value=10000, value=2000, step=500)

    col_btn1, col_btn2 = st.sidebar.columns(2)
    if col_btn1.button("Start"):
        if st.session_state.collector is None:
            st.session_state.collector = _start_collector(output_path, watch_dir, interval_ms)
    if col_btn2.button("Stop"):
        _stop_collector()

    placeholder = st.empty()
    with placeholder.container():
        events = _load_jsonl_tail(output_path, max_lines=200000)
        df = _events_to_df(events, window_ms=window_ms, stride_ms=stride_ms)
        _fit_models_if_needed(df, mode=mode, contamination=contamination, label_column="label")

        val, thresh, alert = _score_last_window(df, mode=mode, percentile=percentile, label_column="label")
        feature_cols = [c for c in df.columns if c != "label"]
        has_features = (not df.empty) and bool(feature_cols)
        col1, col2, col3 = st.columns(3)
        col1.metric("Windows", len(df))
        col2.metric("Score/Proba", f"{val:.3f}" if val is not None else "n/a")
        col3.metric("Seuil", f"{thresh:.3f}" if thresh is not None else "n/a")

        st.subheader("Dernière fenêtre")
        if has_features:
            st.dataframe(df.tail(1).T)
        else:
            st.info("En attente d'événements ou de fenêtres complètes pour calculer les features.")
        st.subheader("Résumé")
        if has_features and len(df.columns) > 0:
            st.dataframe(df.describe().T)
        else:
            st.write("Aucun feature disponible pour le résumé.")
        if alert is not None:
            st.subheader("Alerte")
            st.write("ALERTE" if alert else "NORMAL")

    time.sleep(autorefresh_ms / 1000.0)
    try:
        st.rerun()
    except Exception:
        pass


if __name__ == "__main__":
    main()

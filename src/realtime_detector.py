import os
import time
import threading
import json
from typing import List, Dict, Any

import numpy as np
import pandas as pd
import streamlit as st
try:
    import plotly.express as px
    _PLOTLY = True
except Exception:
    _PLOTLY = False
from sklearn.ensemble import IsolationForest, RandomForestClassifier

from behavior_collector import BehaviorCollector
from features import load_events, windows_to_features
from security_suite import run_all

ALERT_TYPES = {
    "success": {"bg": "#e6ffed", "border": "#2ecc71", "text": "#1f8b4c", "icon": "✅"},
    "error": {"bg": "#ffecec", "border": "#e74c3c", "text": "#a1261a", "icon": "❌"},
    "warning": {"bg": "#fff4e5", "border": "#f39c12", "text": "#7a5408", "icon": "⚠️"},
    "info": {"bg": "#eaf6ff", "border": "#3498db", "text": "#1b5e85", "icon": "ℹ️"},
}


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
    if "alerts" not in st.session_state:
        st.session_state.alerts = []
    if "alert_history" not in st.session_state:
        st.session_state.alert_history = []
    if "alert_settings" not in st.session_state:
        st.session_state.alert_settings = {"duration_ms": 5000, "position": "Top", "animate": True, "source": "Modèle + Règles", "couple_network_model": True}
    if "security_report" not in st.session_state:
        st.session_state.security_report = None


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


def push_alert(kind: str, message: str, duration_ms: int = None):
    k = kind if kind in ALERT_TYPES else "info"
    d = duration_ms if duration_ms is not None else st.session_state.alert_settings.get("duration_ms", 5000)
    alert_id = f"a-{int(time.time()*1000)}-{len(st.session_state.alerts)}"
    st.session_state.alerts.append({"id": alert_id, "kind": k, "message": message, "ts": time.time(), "duration_ms": d})
    st.session_state.alert_history.append({"ts": time.time(), "kind": k, "message": message})


def _dismiss_alert(alert_id: str):
    st.session_state.alerts = [a for a in st.session_state.alerts if a.get("id") != alert_id]


def _expire_alerts():
    now = time.time()
    st.session_state.alerts = [
        a for a in st.session_state.alerts
        if a.get("duration_ms", 0) <= 0 or (now - float(a.get("ts", 0))) * 1000.0 < float(a.get("duration_ms", 0))
    ]


def _inject_alert_css():
    st.markdown(
        """
        <style>
        .alert-wrap { position: relative; z-index: 1000; }
        .alert {
            display: flex; align-items: center; gap: 10px;
            padding: 12px 14px; border-radius: 8px; margin: 8px 0;
            border: 2px solid; font-weight: 600;
        }
        .alert .close-btn {
            margin-left: auto; cursor: pointer; background: transparent; border: none; font-size: 14px;
        }
        .alert.fade-in { animation: fadeIn 250ms ease-in; }
        .alert.fade-out { animation: fadeOut 250ms ease-out; }
        @keyframes fadeIn { from { opacity: 0; transform: translateY(-4px); } to { opacity: 1; transform: translateY(0); } }
        @keyframes fadeOut { from { opacity: 1; } to { opacity: 0; } }
        </style>
        """,
        unsafe_allow_html=True,
    )


def _render_alerts(container):
    _expire_alerts()
    _inject_alert_css()
    animate = bool(st.session_state.alert_settings.get("animate", True))
    if "alert_status" not in st.session_state:
        st.session_state.alert_status = {}
    with container.container():
        st.markdown('<div class="alert-wrap" role="region" aria-label="Alerts">', unsafe_allow_html=True)
        for a in list(st.session_state.alerts):
            t = ALERT_TYPES.get(a["kind"], ALERT_TYPES["info"])
            cls = "alert fade-in" if animate else "alert"
            html = f'''
            <div class="{cls}" role="alert" aria-live="assertive" aria-atomic="true" style="background:{t["bg"]};border-color:{t["border"]};color:{t["text"]}">
                <span>{t["icon"]}</span>
                <span>{a["message"]}</span>
            </div>
            '''
            st.markdown(html, unsafe_allow_html=True)
            if st.button("Fermer", key=f"close-{a['id']}"):
                _dismiss_alert(a["id"])
            if st.button("Archiver", key=f"archive-{a['id']}"):
                st.session_state.alert_status[a["id"]] = "archived"
                st.session_state.alert_history.append({"ts": time.time(), "kind": a["kind"], "message": f"Archivé: {a['message']}"})
                _dismiss_alert(a["id"])
            if st.button("Marquer traité", key=f"handle-{a['id']}"):
                st.session_state.alert_status[a["id"]] = "handled"
                st.session_state.alert_history.append({"ts": time.time(), "kind": a["kind"], "message": f"Traité: {a['message']}"})
        st.markdown('</div>', unsafe_allow_html=True)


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


def _score_last_window(df: pd.DataFrame, mode: str, percentile: float, min_floor: float, margin: float, label_column: str = "label"):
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
        if float(np.std(scores)) < 1e-6:
            thresh_calc = 0.2
        pos = scores[scores > 0]
        if pos.size >= 5:
            thresh_calc = float(np.percentile(pos, percentile))
        else:
            mu = float(np.mean(scores))
            sd = float(np.std(scores))
            thresh_calc = float(mu + 2.0 * sd)
        s_last = float(-m.decision_function(x_last)[0])
        safety_floor = 0.05
        thresh_base = max(float(safety_floor), float(min_floor), float(thresh_calc))
        thresh = float(thresh_base) + float(margin)
        if thresh < safety_floor:
            thresh = float(safety_floor)
        if abs(thresh) < 1e-9:
            thresh = 0.0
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

def _detect_network_scan(df: pd.DataFrame, net_max_thr: float, addrs_thr: float, ports_thr: float, entropy_thr: float) -> Dict[str, Any]:
    if df is None or df.empty:
        return {"scan": False}
    cols = df.columns
    nm = float(df["net_out_max"].tail(20).max()) if "net_out_max" in cols else 0.0
    na = float(df["addrs_distinct"].tail(20).max()) if "addrs_distinct" in cols else 0.0
    npd = float(df["ports_distinct"].tail(20).max()) if "ports_distinct" in cols else 0.0
    pe = float(df["ports_entropy"].tail(20).max()) if "ports_entropy" in cols else 0.0
    scan = bool((nm >= net_max_thr) or (na >= addrs_thr and npd >= ports_thr) or (pe >= entropy_thr))
    return {"scan": scan, "net_out_max": nm, "addrs_distinct": na, "ports_distinct": npd, "ports_entropy": pe}

def _maybe_push_network_scan_alert(df: pd.DataFrame, net_max_thr: float, addrs_thr: float, ports_thr: float, entropy_thr: float) -> Dict[str, Any]:
    res = _detect_network_scan(df, net_max_thr=net_max_thr, addrs_thr=addrs_thr, ports_thr=ports_thr, entropy_thr=entropy_thr)
    if res.get("scan", False) and str(st.session_state.alert_settings.get("source", "Modèle + Règles")) == "Modèle + Règles":
        push_alert("warning", "Scan réseau détecté (pics de connexions/adresses/ports)")
    return res
def _format_model_alert_message(nature: str, model_name: str, val: float, thresh: float, actions: str, features: dict = None) -> str:
    delta = float(val) - max(0.0, float(thresh))
    msg = f"{nature} | Modèle: {model_name} | Score {val:.3f} ≥ Seuil {max(0.0, float(thresh)):.3f} | Δ {delta:.3f}"

    # Ajout des features suspectes si disponibles
    if features:
        suspicious = []
        if features.get("sensitive_reads", 0) > 0:
            suspicious.append(f"sensitive_reads={features['sensitive_reads']:.0f}")
        if features.get("file_modify", 0) > 50:
            suspicious.append(f"file_modify={features['file_modify']:.0f}")
        if features.get("files_per_sec", 0) > 10:
            suspicious.append(f"files/s={features['files_per_sec']:.1f}")
        if features.get("burstiness_cv", 0) > 1.0:
            suspicious.append(f"burst_cv={features['burstiness_cv']:.2f}")
        if features.get("proc_io_read_rate", 0) > 1_000_000:
            suspicious.append(f"io_read={features['proc_io_read_rate']/1e6:.1f}MB/s")
        if features.get("suspicious_io_max", 0) > 0:
            suspicious.append(f"io_suspects={features['suspicious_io_max']:.0f}")

        if suspicious:
            msg += f" | Features: {', '.join(suspicious[:3])}"  # Limite à 3 pour éviter messages trop longs

    msg += f" | Actions: {actions}"
    return msg

def _maybe_push_coupled_model_alert(val: float, thresh: float, ns_scan: bool, features: dict = None, delta: float = 0.05):
    if not ns_scan:
        return
    if val is None or thresh is None:
        return
    if float(val) >= max(0.0, float(thresh) - float(delta)):
        now_ts = time.time()
        cooldown = float(st.session_state.get("alert_cooldown_s", 10.0))
        last_ts = float(st.session_state.get("last_alert_ts", 0.0))
        thresh_disp = max(0.0, float(thresh))
        key = f"{round(val,3)}|{round(thresh_disp,3)}|coupled"
        last_key = str(st.session_state.get("last_alert_key", ""))
        if (now_ts - last_ts) >= cooldown:
            nature = "Anomalie modèle (couplée au scan réseau)"
            model_name = "IsolationForest"
            actions = "investiguer réseau, isoler hôte, ajuster seuil"
            msg = _format_model_alert_message(nature, model_name, val, thresh_disp, actions, features)
            push_alert("warning", msg)
            st.session_state.last_alert_ts = now_ts
            st.session_state.last_alert_key = key
def main():
    _ensure_session_defaults()
    st.set_page_config(page_title="Realtime Detector", layout="wide")

    st.sidebar.header("Paramètres")
    output_path = st.sidebar.text_input("Fichier événements JSONL", value="data/live_events.jsonl")
    watch_dir = st.sidebar.text_input("Répertoire à surveiller", value="data/scenarios_run/live")
    interval_ms = st.sidebar.number_input("Intervalle ms", min_value=50, max_value=2000, value=500, step=50)
    window_ms = st.sidebar.number_input("Fenêtre ms", min_value=1000, max_value=60000, value=10000, step=500, key="sidebar_window_ms")
    stride_ms = st.sidebar.number_input("Stride ms", min_value=200, max_value=10000, value=2000, step=200, key="sidebar_stride_ms")
    mode = st.sidebar.selectbox("Mode", options=["Unsupervised", "Supervised"], index=0)
    contamination = st.sidebar.slider("Contamination (unsup)", min_value=0.01, max_value=0.5, value=0.1, step=0.01)
    percentile = st.sidebar.slider("Seuil percentile (unsup)", min_value=80, max_value=99, value=95, step=1)
    min_floor = st.sidebar.slider("Seuil minimum (unsup)", min_value=0.05, max_value=1.0, value=0.15, step=0.01)
    margin = st.sidebar.slider("Marge seuil (unsup)", min_value=0.0, max_value=1.0, value=0.05, step=0.01)
    st.sidebar.subheader("Scan Réseau (règles)")
    net_max_thr = st.sidebar.number_input("Connexions/s max", min_value=0.0, max_value=1000.0, value=50.0, step=5.0)
    addrs_thr = st.sidebar.number_input("Adresses distinctes", min_value=0.0, max_value=1000.0, value=20.0, step=5.0)
    ports_thr = st.sidebar.number_input("Ports distincts", min_value=0.0, max_value=1000.0, value=20.0, step=5.0)
    entropy_thr = st.sidebar.number_input("Entropie ports", min_value=0.0, max_value=20.0, value=3.5, step=0.1)
    autorefresh_ms = st.sidebar.slider("Auto-refresh ms", min_value=1000, max_value=10000, value=2000, step=500)
    st.sidebar.subheader("Alertes")
    st.session_state.alert_settings["duration_ms"] = st.sidebar.slider("Durée alerte (ms)", min_value=1000, max_value=15000, value=5000, step=500)
    st.session_state.alert_settings["position"] = st.sidebar.selectbox("Position des alertes", options=["Top", "Bottom"], index=0)
    st.session_state.alert_settings["animate"] = st.sidebar.checkbox("Animation", value=True)
    st.session_state.alert_settings["source"] = st.sidebar.selectbox("Source des alertes", options=["Modèle uniquement", "Modèle + Règles"], index=1)
    st.session_state.alert_settings["couple_network_model"] = st.sidebar.checkbox("Coupler scan réseau au modèle", value=True)

    col_btn1, col_btn2 = st.sidebar.columns(2)
    if col_btn1.button("Start"):
        if st.session_state.collector is None:
            st.session_state.collector = _start_collector(output_path, watch_dir, interval_ms)
            push_alert("success", f"Collecte démarrée | Répertoire: {watch_dir} | Fichier: {output_path}")
        else:
            push_alert("info", "Collecte déjà en cours")
    if col_btn2.button("Stop"):
        _stop_collector()
        push_alert("info", "Collecte arrêtée")

    top_alerts = st.empty()
    placeholder = st.empty()
    with placeholder.container():
        if st.session_state.alert_settings.get("position") == "Top":
            _render_alerts(top_alerts)
        events = _load_jsonl_tail(output_path, max_lines=200000)
        df = _events_to_df(events, window_ms=window_ms, stride_ms=stride_ms)
        _fit_models_if_needed(df, mode=mode, contamination=contamination, label_column="label")

        val, thresh, alert = _score_last_window(df, mode=mode, percentile=percentile, min_floor=min_floor, margin=margin, label_column="label")
        feature_cols = [c for c in df.columns if c != "label"]
        has_features = (not df.empty) and bool(feature_cols)
        col1, col2, col3 = st.columns(3)
        col1.metric("Windows", len(df))
        col2.metric("Score/Proba", f"{val:.3f}" if val is not None else "n/a")
        col3.metric("Seuil", f"{max(0.0, (thresh if thresh is not None else 0.0)):.3f}" if thresh is not None else "n/a")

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
        ns = _maybe_push_network_scan_alert(df, net_max_thr=net_max_thr, addrs_thr=addrs_thr, ports_thr=ports_thr, entropy_thr=entropy_thr)
        col4, col5, col6, col7 = st.columns(4)
        col4.metric("Net max", f"{ns.get('net_out_max', 0.0):.1f}")
        col5.metric("Addr distinctes", f"{ns.get('addrs_distinct', 0.0):.0f}")
        col6.metric("Ports distincts", f"{ns.get('ports_distinct', 0.0):.0f}")
        col7.metric("Entropie ports", f"{ns.get('ports_entropy', 0.0):.2f}")
        if has_features:
            if _PLOTLY:
                fa = df[["file_create", "file_delete", "file_modify", "file_move"]].tail(200).sum().reset_index()
                fa.columns = ["action", "count"]
                fig = px.bar(fa, x="action", y="count", title="Actions fichiers (dernières fenêtres)")
                st.plotly_chart(fig, use_container_width=True)
                if "files_per_sec" in df.columns:
                    fig2 = px.line(df.tail(200), y="files_per_sec", title="Files/sec (dernières fenêtres)")
                    st.plotly_chart(fig2, use_container_width=True)
            else:
                st.line_chart(df[["files_per_sec"]].tail(200))
        if has_features:
            csv_bytes = df.tail(500).to_csv(index=False).encode("utf-8")
            st.download_button("Exporter les dernières fenêtres (CSV)", csv_bytes, file_name="windows_last.csv", mime="text/csv")
        if alert is not None:
            st.subheader("Alerte")
            st.write("ALERTE" if alert else "NORMAL")
            if alert and val is not None and thresh is not None:
                now_ts = time.time()
                cooldown = float(st.session_state.get("alert_cooldown_s", 10.0))
                last_ts = float(st.session_state.get("last_alert_ts", 0.0))
                thresh_disp = max(0.0, float(thresh))
                key = f"{round(val,3)}|{round(thresh_disp,3)}"
                last_key = str(st.session_state.get("last_alert_key", ""))
                if (now_ts - last_ts) >= cooldown or key != last_key:
                    nature = "Anomalie modèle (Unsupervised)" if mode == "Unsupervised" else "Anomalie modèle (Supervised)"
                    model_name = "IsolationForest" if mode == "Unsupervised" else "RandomForest"
                    actions = "inspecter processus, valider comportement, ajuster seuil/marge"
                    # Extraction des features de la dernière fenêtre pour l'alerte
                    last_features = df.iloc[-1].to_dict() if not df.empty else None
                    msg = _format_model_alert_message(nature, model_name, val, thresh_disp, actions, last_features)
                    push_alert("warning", msg)
                    st.session_state.last_alert_ts = now_ts
                    st.session_state.last_alert_key = key
        if bool(st.session_state.alert_settings.get("couple_network_model", True)) and ns.get("scan", False):
            last_features = df.iloc[-1].to_dict() if not df.empty else None
            _maybe_push_coupled_model_alert(val, thresh, True, last_features, delta=0.05)
        if st.session_state.alert_settings.get("position") == "Bottom":
            bottom_alerts = st.empty()
            _render_alerts(bottom_alerts)
        with st.expander("Historique des alertes"):
            if st.session_state.alert_history:
                hcols = st.columns([2, 2, 8])
                for item in reversed(st.session_state.alert_history[-20:]):
                    hcols[0].write(time.strftime("%H:%M:%S", time.localtime(item["ts"])))
                    hcols[1].write(item["kind"])
                    hcols[2].write(item["message"])
            else:
                st.write("Aucune alerte enregistrée.")
        with st.expander("Tests de sécurité"):
            colA, colB, colC = st.columns(3)
            min_rate = colA.slider("Taux min requis", min_value=0.5, max_value=0.99, value=0.7, step=0.01)
            max_time_ms = colB.slider("Temps max (ms)", min_value=500, max_value=20000, value=5000, step=100)
            wms = colC.number_input("Fenêtre ms", min_value=1000, max_value=60000, value=window_ms, step=500, key="tests_sec_window_ms")
            sms = colC.number_input("Stride ms", min_value=200, max_value=10000, value=stride_ms, step=200, key="tests_sec_stride_ms")
            if st.button("Lancer les tests"):
                params = {"min_rate": float(min_rate), "max_time_ms": int(max_time_ms), "window_ms": int(wms), "stride_ms": int(sms)}
                try:
                    repo_root = "."
                    res = run_all(repo_root=repo_root, events_path=output_path, models_dir="models", params=params)
                    st.session_state.security_report = res
                    push_alert("info", "Suite de tests de sécurité exécutée")
                except Exception as e:
                    push_alert("error", f"Erreur tests sécurité: {e}")
            if st.session_state.security_report is not None:
                r = st.session_state.security_report
                cols = st.columns(4)
                cols[0].metric("Ransomware rate", f"{r['ransomware_scan']['detection_rate']:.2f}")
                cols[1].metric("Ransomware ms", f"{r['ransomware_scan']['duration_ms']}")
                cols[2].metric("Malware rate", f"{r['malware_detection']['detection_rate']:.2f}")
                cols[3].metric("System OK", "Oui" if r["system_tests"]["passed"] else "Non")
                st.write(r)
                data_bytes = json.dumps(r, ensure_ascii=False, indent=2).encode("utf-8")
                st.download_button("Exporter rapport (JSON)", data_bytes, file_name="security_report.json", mime="application/json")

    # Comment out auto-refresh to avoid threading issues
    # time.sleep(autorefresh_ms / 1000.0)
    # try:
    #     st.rerun()
    # except Exception:
    #     pass
    
    # Only refresh if manually requested
    if st.sidebar.button("Refresh Data"):
        time.sleep(0.1)  # Small delay
        st.rerun()


if __name__ == "__main__":
    main()

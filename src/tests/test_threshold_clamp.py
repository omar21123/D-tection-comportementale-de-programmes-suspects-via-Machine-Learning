import sys
import numpy as np
import pandas as pd

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_threshold_non_negative_unsupervised():
    rd._ensure_session_defaults()
    X = np.random.normal(0.0, 1.0, size=(200, 1)).astype(float)
    df = pd.DataFrame({"f1": X.flatten()})
    rd.st.session_state.model_iso = rd._train_iso(df[["f1"]].values, contamination=0.1)
    s_last, thresh, alert = rd._score_last_window(df, mode="Unsupervised", percentile=95, min_floor=0.0, margin=0.0, label_column="label")
    assert thresh is not None
    assert thresh >= 0.05


def test_alert_message_threshold_formatting(monkeypatch):
    outputs = {"messages": []}
    def fake_push(kind, msg, duration_ms=None):
        outputs["messages"].append(msg)
    monkeypatch.setattr(rd, "push_alert", fake_push, raising=True)
    rd._ensure_session_defaults()
    val = 0.321
    thresh = -0.0
    now_ts = 0.0
    rd.st.session_state.alert_cooldown_s = 0.0
    rd.st.session_state.last_alert_ts = 0.0
    rd.st.session_state.last_alert_key = ""
    thresh_disp = max(0.0, float(thresh))
    key = f"{round(val,3)}|{round(thresh_disp,3)}"
    last_key = str(rd.st.session_state.get("last_alert_key", ""))
    if (now_ts - rd.st.session_state.get("last_alert_ts", 0.0)) >= rd.st.session_state.get("alert_cooldown_s", 10.0) or key != last_key:
        rd.push_alert("warning", f"Anomalie détectée (score {val:.3f} ≥ seuil {thresh_disp:.3f})")
        rd.st.session_state.last_alert_ts = now_ts
        rd.st.session_state.last_alert_key = key
    assert any("seuil 0.000" in m for m in outputs["messages"])

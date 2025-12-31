import sys
import numpy as np
import pandas as pd
import time

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_enriched_model_alert_message(monkeypatch):
    rd._ensure_session_defaults()
    outputs = {"messages": []}
    def fake_push(kind, message, duration_ms=None):
        outputs["messages"].append(message)
    monkeypatch.setattr(rd, "push_alert", fake_push, raising=True)
    val = 0.600
    thresh = 0.500
    nature = "Anomalie modèle (Unsupervised)"
    model_name = "IsolationForest"
    actions = "inspecter processus, valider comportement, ajuster seuil/marge"
    msg = rd._format_model_alert_message(nature, model_name, val, thresh, actions)
    rd.push_alert("warning", msg)
    m = outputs["messages"][0]
    assert "Anomalie modèle" in m
    assert "Modèle:" in m
    assert "Score" in m and "Seuil" in m
    assert "Δ" in m
    assert "Actions:" in m


def test_render_many_alerts_performance(monkeypatch):
    rd._ensure_session_defaults()
    class DummyContainer:
        def container(self):
            class _CM:
                def __enter__(self): return self
                def __exit__(self, a, b, c): return False
            return _CM()
    def fake_markdown(s, unsafe_allow_html=False): pass
    def fake_button(label, key=None): return False
    monkeypatch.setattr(rd.st, "markdown", fake_markdown, raising=True)
    monkeypatch.setattr(rd.st, "button", fake_button, raising=True)
    for i in range(200):
        rd.push_alert("warning", f"A{i}")
    t0 = time.time()
    rd._render_alerts(DummyContainer())
    dt = time.time() - t0
    assert dt < 0.5

import sys
import pandas as pd

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_network_scan_push_alert(monkeypatch):
    rd._ensure_session_defaults()
    messages = []
    def fake_push(kind, message, duration_ms=None):
        messages.append((kind, message))
    monkeypatch.setattr(rd, "push_alert", fake_push, raising=True)
    df = pd.DataFrame({
        "net_out_max": [10, 20, 80],
        "addrs_distinct": [5, 10, 50],
        "ports_distinct": [3, 5, 60],
        "ports_entropy": [1.0, 2.0, 4.0],
    })
    res = rd._maybe_push_network_scan_alert(df, net_max_thr=50.0, addrs_thr=20.0, ports_thr=20.0, entropy_thr=3.5)
    assert res.get("scan", False) is True
    assert any("Scan réseau détecté" in m[1] for m in messages)

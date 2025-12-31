import sys
import types

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_coupled_alert_respects_cooldown(monkeypatch):
    rd._ensure_session_defaults()
    rd.st.session_state.alert_cooldown_s = 10.0
    rd.st.session_state.last_alert_ts = 100.0
    rd.st.session_state.last_alert_key = ""
    pushed = {"count": 0}
    def fake_push(kind, msg, duration_ms=None):
        pushed["count"] += 1
    monkeypatch.setattr(rd, "push_alert", fake_push, raising=True)
    monkeypatch.setattr(rd, "time", types.SimpleNamespace(time=lambda: 105.0))
    rd._maybe_push_coupled_model_alert(0.52, 0.50, True, delta=0.05)
    assert pushed["count"] == 0

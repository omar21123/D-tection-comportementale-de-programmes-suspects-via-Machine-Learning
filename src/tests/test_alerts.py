import time
import types
import sys

import pytest

# Assurer que le dossier src est dans le PYTHONPATH
if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


class DummyContainer:
    def container(self):
        class _CM:
            def __enter__(self):
                return self

            def __exit__(self, exc_type, exc_val, exc_tb):
                return False

        return _CM()


@pytest.fixture(autouse=True)
def reset_session_state(monkeypatch):
    rd._ensure_session_defaults()
    rd.st.session_state.alerts = []
    rd.st.session_state.alert_history = []
    rd.st.session_state.alert_settings = {"duration_ms": 2000, "position": "Top", "animate": True}
    # Stub des sorties Streamlit
    outputs = {"markdown": [], "buttons": []}

    def fake_markdown(s, unsafe_allow_html=False):
        outputs["markdown"].append(s)
        return None

    def fake_button(label, key=None):
        outputs["buttons"].append({"label": label, "key": key})
        return False

    monkeypatch.setattr(rd.st, "markdown", fake_markdown, raising=True)
    monkeypatch.setattr(rd.st, "button", fake_button, raising=True)

    yield outputs


def test_alert_display_basic(reset_session_state):
    outputs = reset_session_state
    rd.push_alert("info", "Information test", duration_ms=1500)
    rd._render_alerts(DummyContainer())
    html_blocks = [s for s in outputs["markdown"] if "alert-wrap" in s or "role=\"alert\"" in s]
    assert any("Information test" in s for s in outputs["markdown"]), "Le contenu de l'alerte doit être visible"
    assert any("aria-live" in s for s in outputs["markdown"]), "Accessibilité ARIA requise"
    assert len(html_blocks) >= 1, "Le wrapper ou le bloc d'alerte doit être rendu"


def test_alert_types_colors(reset_session_state):
    outputs = reset_session_state
    rd.push_alert("success", "OK", duration_ms=1000)
    rd.push_alert("error", "ERREUR", duration_ms=1000)
    rd._render_alerts(DummyContainer())
    # Vérifier que les couleurs/accents par type sont injectés
    assert any(rd.ALERT_TYPES["success"]["border"] in s for s in outputs["markdown"]), "Couleur success absente"
    assert any(rd.ALERT_TYPES["error"]["border"] in s for s in outputs["markdown"]), "Couleur error absente"


def test_alert_expiration(monkeypatch, reset_session_state):
    outputs = reset_session_state
    start = time.time()
    rd.push_alert("warning", "Expire vite", duration_ms=500)
    # Avancer le temps de 1 seconde
    monkeypatch.setattr(rd, "time", types.SimpleNamespace(time=lambda: start + 1.0))
    rd._expire_alerts()
    assert len(rd.st.session_state.alerts) == 0, "L'alerte doit expirer après sa durée"


def test_manual_close(monkeypatch, reset_session_state):
    outputs = reset_session_state
    rd.push_alert("info", "Fermer moi", duration_ms=5000)
    # Simuler un clic sur "Fermer" pour la première alerte
    clicked = {"count": 0}

    def fake_button(label, key=None):
        if "Fermer" in label and clicked["count"] == 0:
            clicked["count"] += 1
            return True
        return False

    monkeypatch.setattr(rd.st, "button", fake_button, raising=True)
    rd._render_alerts(DummyContainer())
    assert len(rd.st.session_state.alerts) == 0, "La fermeture manuelle doit supprimer l'alerte"


def test_alert_history(reset_session_state):
    outputs = reset_session_state
    rd.push_alert("info", "Message A", duration_ms=1000)
    rd.push_alert("warning", "Message B", duration_ms=1000)
    assert len(rd.st.session_state.alert_history) >= 2, "Historique doit enregistrer les alertes"

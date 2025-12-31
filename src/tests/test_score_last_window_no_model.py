import sys
import numpy as np
import pandas as pd

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_score_last_window_unsup_no_model():
    rd._ensure_session_defaults()
    rd.st.session_state.model_iso = None
    df = pd.DataFrame({"f1": np.random.randn(10)})
    s, t, a = rd._score_last_window(df, mode="Unsupervised", percentile=95, min_floor=0.1, margin=0.0, label_column="label")
    assert s is None and t is None and a is None


def test_score_last_window_sup_no_model():
    rd._ensure_session_defaults()
    rd.st.session_state.model_rf = None
    df = pd.DataFrame({"f1": np.random.randn(10), "label": [0]*10})
    s, t, a = rd._score_last_window(df, mode="Supervised", percentile=95, min_floor=0.1, margin=0.0, label_column="label")
    assert s is None and t is None and a is None

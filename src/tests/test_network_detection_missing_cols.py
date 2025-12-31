import sys
import pandas as pd

if "src" not in sys.path:
    sys.path.append("src")

import realtime_detector as rd


def test_network_scan_missing_columns():
    df = pd.DataFrame({"foo": [1, 2, 3]})
    res = rd._detect_network_scan(df, net_max_thr=1.0, addrs_thr=1.0, ports_thr=1.0, entropy_thr=0.5)
    assert res["scan"] is False
    assert res["net_out_max"] == 0.0
    assert res["addrs_distinct"] == 0.0
    assert res["ports_distinct"] == 0.0
    assert res["ports_entropy"] == 0.0

import os
import sys
import pandas as pd
sys.path.append(os.path.join(os.getcwd(), "src"))
from realtime_detector import _detect_network_scan

def test_detect_network_scan_positive():
    df = pd.DataFrame({
        "net_out_max": [10, 20, 80],  # high spike
        "addrs_distinct": [5, 10, 50],
        "ports_distinct": [3, 5, 60],
        "ports_entropy": [1.0, 2.0, 4.0],
    })
    res = _detect_network_scan(df, net_max_thr=50.0, addrs_thr=20.0, ports_thr=20.0, entropy_thr=3.5)
    assert res["scan"] is True

def test_detect_network_scan_negative():
    df = pd.DataFrame({
        "net_out_max": [5, 7, 9],
        "addrs_distinct": [1, 2, 3],
        "ports_distinct": [1, 2, 3],
        "ports_entropy": [0.5, 0.7, 0.8],
    })
    res = _detect_network_scan(df, net_max_thr=50.0, addrs_thr=20.0, ports_thr=20.0, entropy_thr=3.5)
    assert res["scan"] is False

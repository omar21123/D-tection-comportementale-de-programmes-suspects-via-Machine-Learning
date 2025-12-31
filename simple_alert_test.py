"""
Simple test to verify alerts are generated from test events
"""
import sys
import json
import time
import pandas as pd
import numpy as np
from pathlib import Path

# Add src to path
sys.path.insert(0, 'src')

from features import windows_to_features
from security_suite import _load_jsonl
from realtime_detector import _ensure_session_defaults, push_alert, ALERT_TYPES, _render_alerts, _detect_network_scan, _maybe_push_network_scan_alert
import streamlit as st


def test_alerts_from_events():
    """Test if alerts are generated from test events"""
    print("Loading test events...")
    events = _load_jsonl('data/scenarios_run/test_events.jsonl')
    print(f"Loaded {len(events)} events")
    
    print("Creating feature windows...")
    features = windows_to_features(events, window_ms=10000, stride_ms=2000)
    print(f"Created {len(features)} feature windows")
    
    # Convert to DataFrame for processing
    df = pd.DataFrame(features)
    df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)
    print(f"Features DataFrame shape: {df.shape}")
    
    # Test network scan detection with default thresholds
    print("\nTesting network scan detection...")
    net_max_thr = 50.0   # Default from Streamlit
    addrs_thr = 20.0     # Default from Streamlit
    ports_thr = 20.0     # Default from Streamlit
    entropy_thr = 3.5    # Default from Streamlit
    
    # Check the last few windows for potential alerts
    for i in range(max(0, len(df) - 5), len(df)):
        window_df = df.iloc[:i+1]  # All data up to current window
        result = _detect_network_scan(window_df, net_max_thr, addrs_thr, ports_thr, entropy_thr)
        
        print(f"Window {i}: net_out_max={result.get('net_out_max', 0):.1f}, "
              f"addrs_distinct={result.get('addrs_distinct', 0):.0f}, "
              f"ports_distinct={result.get('ports_distinct', 0):.0f}, "
              f"scan_detected={result.get('scan', False)}")
        
        if result.get('scan', False):
            print(f"  -> ALERT WOULD BE TRIGGERED for window {i}!")
    
    # Now test with the actual alert pushing function
    print("\nTesting alert generation with actual Streamlit functions...")
    
    # Initialize session state for alerts
    _ensure_session_defaults()
    
    # Clear any existing alerts
    st.session_state.alerts = []
    st.session_state.alert_history = []
    
    # Test the network scan alert function
    for i in range(max(0, len(df) - 3), len(df)):
        window_df = df.iloc[:i+1]
        _maybe_push_network_scan_alert(window_df, net_max_thr, addrs_thr, ports_thr, entropy_thr)
    
    print(f"Generated {len(st.session_state.alerts)} alerts in session state")
    print(f"Alert history has {len(st.session_state.alert_history)} entries")
    
    for i, alert in enumerate(st.session_state.alert_history):
        print(f"  Alert {i+1}: [{alert['kind']}] {alert['message'][:100]}...")
    
    return len(st.session_state.alerts) > 0


if __name__ == "__main__":
    success = test_alerts_from_events()
    print(f"\nAlert test {'SUCCESS' if success else 'FAILED'}")
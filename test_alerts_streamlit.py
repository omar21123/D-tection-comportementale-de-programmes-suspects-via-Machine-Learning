"""
Test script to simulate malicious scenarios and display alerts in Streamlit
"""
import os
import time
import threading
import subprocess
import sys
from pathlib import Path

# Add src to path
sys.path.insert(0, 'src')

from scenarios.burst_files import run as burst_files_run
from scenarios.port_scan import run as port_scan_run
from scenarios.ransomware_like import run as ransomware_run
from scenarios.read_sensitive_dummy import run as read_sensitive_run
from scenarios.cpu_bruteforce_sim import run as cpu_bruteforce_run
from scenarios.benign import run as benign_run
from behavior_collector import BehaviorCollector


def run_scenario_test():
    """Run various scenarios to generate alerts and test Streamlit display"""
    print("Starting scenario test for Streamlit alerts...")
    
    # Create data directory if it doesn't exist
    os.makedirs("data/scenarios_run", exist_ok=True)
    os.makedirs("data/test_data", exist_ok=True)
    
    # Set up event collection
    events_path = "data/scenarios_run/test_events.jsonl"
    watch_dir = "data/scenarios_run"
    
    # Start behavior collector
    collector = BehaviorCollector(output_path=events_path, watch_dirs=[watch_dir], interval_ms=200)
    collector.start()
    
    print("Collector started, running scenarios...")
    
    try:
        # Run different scenarios to generate alerts
        print("1. Running burst files scenario...")
        burst_files_run(base_dir="data/scenarios_run/burst", count=50, duration_s=5.0)
        time.sleep(2)
        
        print("2. Running port scan scenario...")
        port_scan_thread = threading.Thread(
            target=port_scan_run, 
            kwargs={"host": "127.0.0.1", "base_port": 9000, "connections_per_sec": 100, "duration_s": 5.0},
            daemon=True
        )
        port_scan_thread.start()
        time.sleep(2)
        
        print("3. Running ransomware-like scenario...")
        ransomware_thread = threading.Thread(
            target=ransomware_run,
            kwargs={"base_dir": "data/scenarios_run/ransom", "files_count": 100, "duration_s": 5.0},
            daemon=True
        )
        ransomware_thread.start()
        time.sleep(2)
        
        print("4. Running sensitive file read scenario...")
        read_sensitive_run(
            base_dir="data/test_data", 
            duration_s=3.0
        )
        time.sleep(2)
        
        print("5. Running CPU bruteforce scenario...")
        cpu_bruteforce_run(duration_s=3.0)
        time.sleep(2)
        
        print("6. Running benign scenario (for comparison)...")
        from scenarios.benign import run as benign_run
        benign_run(base_dir="data/scenarios_run/benign", duration_s=3.0)
        time.sleep(2)
        
        print("All scenarios completed. Collector will continue running for 10 more seconds...")
        time.sleep(10)
        
    finally:
        # Stop collector
        collector.stop()
        print("Collector stopped.")
    
    print(f"Events collected in: {events_path}")
    print("To view alerts in Streamlit, run: streamlit run src/realtime_detector.py")


def run_streamlit_with_test_data():
    """Run the Streamlit interface with test data to display alerts"""
    print("Starting Streamlit interface with test data...")
    
    # Set up the test data
    events_path = "data/scenarios_run/test_events.jsonl"
    watch_dir = "data/scenarios_run"
    
    # Create a simple test script that starts the Streamlit app with our test data
    import realtime_detector as rd
    
    # Initialize session state
    rd._ensure_session_defaults()
    
    # Add test alerts to demonstrate functionality
    rd.push_alert("info", "Test alert: Streamlit interface initialized successfully", duration_ms=5000)
    rd.push_alert("warning", "Test alert: Network scan detection threshold reached", duration_ms=7000)
    rd.push_alert("error", "Test alert: High-risk behavior detected (ransomware-like activity)", duration_ms=8000)
    rd.push_alert("success", "Test alert: System is operational and monitoring events", duration_ms=6000)
    
    print("Test alerts pushed to Streamlit interface")
    print("Now run: streamlit run src/realtime_detector.py")
    print("Or run: python -c \"import realtime_detector; realtime_detector.main()\"")


if __name__ == "__main__":
    # Run the scenario test to generate events
    run_scenario_test()
    
    # Then run Streamlit with test data
    run_streamlit_with_test_data()
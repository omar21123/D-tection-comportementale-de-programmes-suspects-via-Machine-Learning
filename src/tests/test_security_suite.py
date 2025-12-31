import os
import sys
import time
import json
sys.path.append(os.path.join(os.getcwd(), "src"))
from security_suite import run_ransomware_scan, run_system_security_tests, run_malware_detection, run_configuration_audit, run_all

def _make_synth_events(tmp_path):
    p = tmp_path / "live.jsonl"
    items = []
    ts = int(time.time() * 1000)
    for i in range(200):
        items.append({"ts_ms": ts + i, "type": "file", "action": "create", "path": f"/tmp/file_{i}.txt"})
    for i in range(50):
        items.append({"ts_ms": ts + 500 + i, "type": "file", "action": "modify", "path": f"/tmp/file_{i}.encrypted"})
    with open(p, "w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps(it) + "\n")
    return str(p)

def test_ransomware_scan_minimal(tmp_path):
    ev = _make_synth_events(tmp_path)
    r = run_ransomware_scan(events_path=ev, models_dir="models", window_ms=10000, stride_ms=2000, min_detection_rate=0.0, max_time_ms=10000)
    assert "detection_rate" in r
    assert "duration_ms" in r
    assert "signatures" in r
    assert r["duration_ms"] <= 10000

def test_system_security_tests_repo_root():
    repo_root = "."
    r = run_system_security_tests(repo_root=repo_root)
    assert "vulnerabilities" in r
    assert "permissions" in r
    assert "config" in r
    assert isinstance(r["passed"], bool)

def test_malware_detection_minimal(tmp_path):
    ev = _make_synth_events(tmp_path)
    r = run_malware_detection(events_path=ev, models_dir="models", window_ms=10000, stride_ms=2000, min_detection_rate=0.0, max_time_ms=10000)
    assert "detection_rate" in r
    assert "duration_ms" in r
    assert isinstance(r["passed"], bool)

def test_configuration_audit():
    repo_root = "."
    r = run_configuration_audit(repo_root=repo_root)
    assert "ok" in r
    assert "suggestions" in r

def test_run_all_succeeds(tmp_path):
    ev = _make_synth_events(tmp_path)
    params = {"min_rate": 0.0, "max_time_ms": 10000, "window_ms": 10000, "stride_ms": 2000}
    r = run_all(repo_root=".", events_path=ev, models_dir="models", params=params)
    assert "ransomware_scan" in r
    assert "malware_detection" in r
    assert "system_tests" in r
    assert "config_audit" in r

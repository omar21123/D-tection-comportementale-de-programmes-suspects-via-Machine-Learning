import os
import time
import json
import math
from typing import List, Dict, Any, Tuple
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.ensemble import IsolationForest
from features import windows_to_features

def _load_jsonl(path: str) -> List[Dict[str, Any]]:
    if not os.path.exists(path):
        return []
    out = []
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    out.append(json.loads(line))
                except Exception:
                    continue
    except Exception:
        return []
    return out

def _score_with_models(feats: pd.DataFrame, models_dir: str) -> List[float]:
    scores = []
    rf_path = os.path.join(models_dir, "randomforest.pkl")
    iso_path = os.path.join(models_dir, "isolationforest.pkl")
    rf = None
    iso = None
    try:
        import pickle
        if os.path.exists(rf_path):
            with open(rf_path, "rb") as f:
                rf = pickle.load(f)
        if os.path.exists(iso_path):
            with open(iso_path, "rb") as f:
                iso = pickle.load(f)
    except Exception:
        rf = None
        iso = None
    X = feats.values if len(feats) else np.zeros((0, 1))
    if rf is not None and hasattr(rf, "predict_proba") and len(X) > 0:
        try:
            p = rf.predict_proba(X)
            if p.shape[1] > 1:
                scores = [float(x) for x in p[:, 1]]
            else:
                scores = [float(x) for x in p[:, 0]]
        except Exception:
            scores = []
    elif iso is not None and len(X) > 0:
        try:
            s = iso.decision_function(X)
            scores = [float(-x) for x in s]
        except Exception:
            scores = []
    return scores

def _detect_ransomware_signatures(events: List[Dict[str, Any]]) -> Dict[str, Any]:
    note_keywords = ["readme_for_decrypt", "decrypt", "how_to_decrypt", "recover_files", "ransom"]
    exts = [".locky", ".ryuk", ".wannacry", ".crypt", ".encrypted", ".enc"]
    hits = []
    for e in events:
        p = str(e.get("path", "")).lower()
        fn = os.path.basename(p)
        if any(k in fn for k in note_keywords):
            hits.append({"type": "note", "path": p})
        if any(fn.endswith(x) for x in exts):
            hits.append({"type": "ext", "path": p})
    return {"count": len(hits), "items": hits}

def _behavioral_anomaly_metrics(events: List[Dict[str, Any]], window_ms: int, stride_ms: int) -> Dict[str, Any]:
    feats = windows_to_features(events, window_ms=window_ms, stride_ms=stride_ms)
    df = pd.DataFrame(feats)
    files_cols = [c for c in ["files_per_sec", "file_create", "file_delete", "file_modify", "file_move"] if c in df.columns]
    file_burst = float(df[files_cols].tail(50).sum().sum()) if len(df) else 0.0
    write_cols = [c for c in ["io_write_bps", "io_read_bps"] if c in df.columns]
    io_activity = float(df[write_cols].tail(50).sum().sum()) if len(df) else 0.0
    return {"windows": int(len(df)), "file_burst": file_burst, "io_activity": io_activity, "features": df}

def _encryption_vulnerability_check(events: List[Dict[str, Any]], window_ms: int, stride_ms: int) -> Dict[str, Any]:
    feats = windows_to_features(events, window_ms=window_ms, stride_ms=stride_ms)
    df = pd.DataFrame(feats)
    risk = 0.0
    if "files_per_sec" in df.columns:
        v = float(df["files_per_sec"].tail(100).mean() if len(df) else 0.0)
        if v > 50.0:
            risk += 0.4
    if "io_write_bps" in df.columns:
        w = float(df["io_write_bps"].tail(100).mean() if len(df) else 0.0)
        if w > 5e6:
            risk += 0.4
    if "file_modify" in df.columns:
        m = float(df["file_modify"].tail(100).sum() if len(df) else 0.0)
        if m > 500.0:
            risk += 0.2
    return {"risk_score": min(1.0, risk), "features": df}

def _system_vulnerability_analysis(repo_root: str) -> Dict[str, Any]:
    compose_path = os.path.join(repo_root, "docker-compose.yml")
    seccomp_path = os.path.join(repo_root, "seccomp.json")
    compose_text = ""
    seccomp_text = ""
    try:
        if os.path.exists(compose_path):
            with open(compose_path, "r", encoding="utf-8") as f:
                compose_text = f.read()
        if os.path.exists(seccomp_path):
            with open(seccomp_path, "r", encoding="utf-8") as f:
                seccomp_text = f.read()
    except Exception:
        compose_text = ""
        seccomp_text = ""
    issues = []
    if "security_opt" not in compose_text:
        issues.append("security_opt_absent")
    if "\"defaultAction\": \"SCMP_ACT_ALLOW\"" in seccomp_text:
        issues.append("seccomp_permissive")
    if "xpack.security.enabled=false" in compose_text:
        issues.append("elasticsearch_security_disabled")
    return {"issues": issues}

def _permissions_access_audit(paths: List[str]) -> Dict[str, Any]:
    results = []
    for p in paths:
        exists = os.path.exists(p)
        writeable = os.access(p, os.W_OK) if exists else False
        readable = os.access(p, os.R_OK) if exists else False
        executable = os.access(p, os.X_OK) if exists else False
        results.append({"path": p, "exists": bool(exists), "readable": bool(readable), "writeable": bool(writeable), "executable": bool(executable)})
    risky = [r for r in results if r["exists"] and r["writeable"] and not r["readable"]]
    return {"entries": results, "risky": risky}

def _config_security_audit(repo_root: str) -> Dict[str, Any]:
    compose_path = os.path.join(repo_root, "docker-compose.yml")
    ok = False
    try:
        if os.path.exists(compose_path):
            with open(compose_path, "r", encoding="utf-8") as f:
                t = f.read()
            ok = all(k in t for k in ["detector-ui", "security_opt", "es-exporter"])
    except Exception:
        ok = False
    suggestions = []
    if not ok:
        suggestions.append("compose_missing_security_opts")
    return {"ok": ok, "suggestions": suggestions}

def run_ransomware_scan(events_path: str, models_dir: str, window_ms: int, stride_ms: int, min_detection_rate: float, max_time_ms: int) -> Dict[str, Any]:
    t0 = time.time()
    events = _load_jsonl(events_path)
    sig = _detect_ransomware_signatures(events)
    behavior = _behavioral_anomaly_metrics(events, window_ms=window_ms, stride_ms=stride_ms)
    feats = behavior["features"]
    scores = _score_with_models(feats.drop(columns=[c for c in ["label"] if c in feats.columns]) if len(feats) else feats, models_dir=models_dir)
    rate = float(np.mean([1.0 if s >= 0.5 else 0.0 for s in scores])) if len(scores) else 0.0
    dt = int((time.time() - t0) * 1000)
    passed = rate >= float(min_detection_rate) and dt <= int(max_time_ms)
    suggestions = []
    if sig["count"] > 0 and rate < min_detection_rate:
        suggestions.append("augment_model_with_signature_features")
    if behavior["file_burst"] > 1000.0 and rate < min_detection_rate:
        suggestions.append("tune_thresholds_for_file_burst")
    return {"detection_rate": rate, "duration_ms": dt, "signatures": sig, "passed": bool(passed), "suggestions": suggestions}

def run_system_security_tests(repo_root: str) -> Dict[str, Any]:
    vulns = _system_vulnerability_analysis(repo_root)
    perms = _permissions_access_audit([os.path.join(repo_root, "data"), os.path.join(repo_root, "models"), os.path.join(repo_root, "logs")])
    cfg = _config_security_audit(repo_root)
    passed = len(vulns["issues"]) == 0 and len(perms["risky"]) == 0 and bool(cfg["ok"])
    report = {"vulnerabilities": vulns, "permissions": perms, "config": cfg, "passed": bool(passed)}
    return report

def run_malware_detection(events_path: str, models_dir: str, window_ms: int, stride_ms: int, min_detection_rate: float, max_time_ms: int) -> Dict[str, Any]:
    t0 = time.time()
    events = _load_jsonl(events_path)
    feats = windows_to_features(events, window_ms=window_ms, stride_ms=stride_ms)
    df = pd.DataFrame(feats)
    scores = _score_with_models(df.drop(columns=[c for c in ["label"] if c in df.columns]) if len(df) else df, models_dir=models_dir)
    rate = float(np.mean([1.0 if s >= 0.5 else 0.0 for s in scores])) if len(scores) else 0.0
    dt = int((time.time() - t0) * 1000)
    passed = rate >= float(min_detection_rate) and dt <= int(max_time_ms)
    suggestions = []
    if rate < min_detection_rate:
        suggestions.append("collect_more_malicious_samples")
        suggestions.append("adjust_feature_window_and_stride")
    return {"detection_rate": rate, "duration_ms": dt, "passed": bool(passed), "suggestions": suggestions}

def run_configuration_audit(repo_root: str) -> Dict[str, Any]:
    cfg = _config_security_audit(repo_root)
    suggestions = []
    if not cfg["ok"]:
        suggestions.append("ensure_security_opt_present_for_all_services")
    return {"ok": bool(cfg["ok"]), "suggestions": suggestions}

def run_all(repo_root: str, events_path: str, models_dir: str, params: Dict[str, Any]) -> Dict[str, Any]:
    r1 = run_ransomware_scan(events_path=events_path, models_dir=models_dir, window_ms=int(params.get("window_ms", 10000)), stride_ms=int(params.get("stride_ms", 2000)), min_detection_rate=float(params.get("min_rate", 0.7)), max_time_ms=int(params.get("max_time_ms", 5000)))
    r2 = run_malware_detection(events_path=events_path, models_dir=models_dir, window_ms=int(params.get("window_ms", 10000)), stride_ms=int(params.get("stride_ms", 2000)), min_detection_rate=float(params.get("min_rate", 0.7)), max_time_ms=int(params.get("max_time_ms", 5000)))
    r3 = run_system_security_tests(repo_root=repo_root)
    r4 = run_configuration_audit(repo_root=repo_root)
    return {"ransomware_scan": r1, "malware_detection": r2, "system_tests": r3, "config_audit": r4}

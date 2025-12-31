import json
import math
import os
from collections import Counter
from typing import Dict, List, Any, Tuple


def _shannon_entropy_from_counts(counts: Counter) -> float:
    total = sum(counts.values())
    if total == 0:
        return 0.0
    ent = 0.0
    for c in counts.values():
        p = c / total
        if p > 0:
            ent -= p * math.log2(p)
    return ent


def _char_entropy(strings: List[str]) -> float:
    cnt = Counter()
    for s in strings:
        cnt.update(list(s))
    return _shannon_entropy_from_counts(cnt)


def _entropy(values: List[Any]) -> float:
    cnt = Counter(values)
    return _shannon_entropy_from_counts(cnt)


def _inter_arrival_cv(timestamps_ms: List[int]) -> float:
    if len(timestamps_ms) < 2:
        return 0.0
    timestamps_ms = sorted(timestamps_ms)
    diffs = [timestamps_ms[i+1] - timestamps_ms[i] for i in range(len(timestamps_ms)-1)]
    mean = sum(diffs) / len(diffs)
    if mean == 0:
        return 0.0
    var = sum((d - mean) ** 2 for d in diffs) / len(diffs)
    std = math.sqrt(var)
    return std / mean


def extract_features_for_window(events: List[Dict[str, Any]], window_ms: int = 10_000) -> Dict[str, float]:
    # Split by type
    proc = [e for e in events if e.get("type") == "process"]
    net = [e for e in events if e.get("type") == "network"]
    fil = [e for e in events if e.get("type") == "file"]
    proc_io = [e for e in events if e.get("type") == "process_io"]

    # Process metrics
    cpu_vals = [float(e.get("cpu_percent", 0.0)) for e in proc]
    ram_vals = [float(e.get("ram_used_bytes", 0.0)) for e in proc]
    io_read = [float(e.get("io_read_bytes", 0.0)) for e in proc]
    io_write = [float(e.get("io_write_bytes", 0.0)) for e in proc]
    threads_vals = [float(e.get("threads_total", 0.0)) for e in proc]

    def _stats(arr: List[float]) -> Tuple[float, float, float]:
        if not arr:
            return 0.0, 0.0, 0.0
        mean = sum(arr) / len(arr)
        var = sum((x - mean) ** 2 for x in arr) / len(arr)
        std = math.sqrt(var)
        return mean, std, max(arr)

    cpu_mean, cpu_std, cpu_max = _stats(cpu_vals)
    ram_mean, ram_std, ram_max = _stats(ram_vals)
    thr_mean, thr_std, thr_max = _stats(threads_vals)
    io_read_sum = sum(io_read)
    io_write_sum = sum(io_write)
    io_read_rate = io_read_sum / (window_ms / 1000.0)
    io_write_rate = io_write_sum / (window_ms / 1000.0)
    io_wr_rd_ratio = (io_write_sum + 1.0) / (io_read_sum + 1.0)

    # Network metrics
    outgoing_counts = [int(e.get("outgoing_count", 0)) for e in net]
    remote_ports = []
    remote_addrs = []
    for e in net:
        remote_ports.extend(list(e.get("remote_ports", [])))
        remote_addrs.extend(list(e.get("distinct_remote_addrs", [])))
    net_mean, net_std, net_max = _stats([float(x) for x in outgoing_counts])
    ports_entropy = _entropy(remote_ports)
    addrs_distinct = len(set(remote_addrs))
    ports_distinct = len(set(remote_ports))

    # File metrics
    actions = [e.get("action", "") for e in fil]
    file_paths = [e.get("path", "") for e in fil]
    file_ts = [int(e.get("ts_ms", 0)) for e in fil]
    create_cnt = sum(1 for a in actions if a == "create")
    delete_cnt = sum(1 for a in actions if a == "delete")
    modify_cnt = sum(1 for a in actions if a == "modify")
    move_cnt = sum(1 for a in actions if a == "move")
    files_per_sec = len(fil) / (window_ms / 1000.0)
    path_entropy = _char_entropy(file_paths)
    burstiness_cv = _inter_arrival_cv(file_ts)
    sensitive_reads = sum(1 for p in file_paths if "fake_passwd" in p)

    # Path-derived features
    sep = os.path.sep
    depths = [p.count(sep) for p in file_paths if p]
    depth_mean, depth_std, depth_max = _stats([float(d) for d in depths])
    exts = [os.path.splitext(p)[1].lower() for p in file_paths if p]
    ext_distinct = len(set(exts))

    # Process IO metrics (nouveaux features pour détecter lectures/écritures intensives)
    suspicious_io_counts = [int(e.get("suspicious_io_count", 0)) for e in proc_io]
    proc_io_read = [float(e.get("total_read_bytes", 0.0)) for e in proc_io]
    proc_io_write = [float(e.get("total_write_bytes", 0.0)) for e in proc_io]

    suspicious_io_mean, suspicious_io_std, suspicious_io_max = _stats([float(x) for x in suspicious_io_counts])
    proc_io_read_sum = sum(proc_io_read)
    proc_io_write_sum = sum(proc_io_write)
    proc_io_read_rate = proc_io_read_sum / (window_ms / 1000.0)
    proc_io_write_rate = proc_io_write_sum / (window_ms / 1000.0)
    proc_io_ratio = (proc_io_write_sum + 1.0) / (proc_io_read_sum + 1.0)

    return {
        # Counts
        "count_process": float(len(proc)),
        "count_network": float(len(net)),
        "count_file": float(len(fil)),
        # CPU/RAM/Threads
        "cpu_mean": cpu_mean,
        "cpu_std": cpu_std,
        "cpu_max": cpu_max,
        "ram_mean": ram_mean,
        "ram_std": ram_std,
        "ram_max": ram_max,
        "threads_mean": thr_mean,
        "threads_std": thr_std,
        "threads_max": thr_max,
        # IO
        "io_read_rate": io_read_rate,
        "io_write_rate": io_write_rate,
        "io_wr_rd_ratio": io_wr_rd_ratio,
        # Network
        "net_out_mean": net_mean,
        "net_out_std": net_std,
        "net_out_max": net_max,
        "ports_entropy": ports_entropy,
        "ports_distinct": float(ports_distinct),
        "addrs_distinct": float(addrs_distinct),
        # Files
        "file_create": float(create_cnt),
        "file_delete": float(delete_cnt),
        "file_modify": float(modify_cnt),
        "file_move": float(move_cnt),
        "files_per_sec": files_per_sec,
        "path_entropy": path_entropy,
        "burstiness_cv": burstiness_cv,
        "sensitive_reads": float(sensitive_reads),
        # Paths
        "path_depth_mean": depth_mean,
        "path_depth_std": depth_std,
        "path_depth_max": depth_max,
        "ext_distinct": float(ext_distinct),
        # Process IO (nouveaux features pour détecter activité IO suspecte)
        "count_process_io": float(len(proc_io)),
        "suspicious_io_mean": suspicious_io_mean,
        "suspicious_io_std": suspicious_io_std,
        "suspicious_io_max": suspicious_io_max,
        "proc_io_read_rate": proc_io_read_rate,
        "proc_io_write_rate": proc_io_write_rate,
        "proc_io_ratio": proc_io_ratio,
    }


def load_events(jsonl_path: str) -> List[Dict[str, Any]]:
    evs: List[Dict[str, Any]] = []
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                evs.append(json.loads(line))
            except Exception:
                continue
    evs.sort(key=lambda e: int(e.get("ts_ms", 0)))
    return evs


def build_windows(events: List[Dict[str, Any]], window_ms: int = 10_000, stride_ms: int = 2_000) -> List[List[Dict[str, Any]]]:
    if not events:
        return []
    t0 = int(events[0].get("ts_ms", 0))
    t_end = int(events[-1].get("ts_ms", 0))
    windows: List[List[Dict[str, Any]]] = []
    start = t0
    idx_start = 0
    idx_end = 0
    n = len(events)

    while start + window_ms <= t_end and idx_start < n:
        end = start + window_ms
        # advance idx_start
        while idx_start < n and int(events[idx_start].get("ts_ms", 0)) < start:
            idx_start += 1
        # advance idx_end
        idx_end = max(idx_end, idx_start)
        while idx_end < n and int(events[idx_end].get("ts_ms", 0)) < end:
            idx_end += 1
        windows.append(events[idx_start:idx_end])
        start += stride_ms
    return windows


def windows_to_features(events: List[Dict[str, Any]], window_ms: int = 10_000, stride_ms: int = 2_000) -> List[Dict[str, float]]:
    feats: List[Dict[str, float]] = []
    for w in build_windows(events, window_ms=window_ms, stride_ms=stride_ms):
        feats.append(extract_features_for_window(w, window_ms=window_ms))
    return feats


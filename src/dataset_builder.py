import argparse
import os
import shutil
import time
from pathlib import Path

from behavior_collector import BehaviorCollector
from scenarios import benign, burst_files, port_scan, read_sensitive_dummy, ransomware_like, cpu_bruteforce_sim


def ensure_base_dirs():
    Path("data").mkdir(parents=True, exist_ok=True)
    Path("data/scenarios_run").mkdir(parents=True, exist_ok=True)


def run_with_collector(output_path: str, scenario_fn, scenario_kwargs: dict, min_events: int):
    ensure_base_dirs()
    watch_dirs = ["data/scenarios_run"]
    collector = BehaviorCollector(output_path=output_path, watch_dirs=watch_dirs, interval_ms=200)
    collector.start()
    try:
        scenario_fn(**scenario_kwargs)
        while collector.writer.event_count < min_events:
            time.sleep(0.5)
    finally:
        collector.stop()


def generate_benign(target_events: int = 10000):
    out = "data/benign.jsonl"
    run_with_collector(
        output_path=out,
        scenario_fn=benign.run,
        scenario_kwargs={"base_dir": "data/scenarios_run/benign", "duration_s": 30.0},
        min_events=target_events,
    )
    return out


def generate_malicious(target_events: int = 8000):
    out = "data/malicious.jsonl"
    base = "data/scenarios_run/malicious"
    os.makedirs(base, exist_ok=True)

    collector = BehaviorCollector(output_path=out, watch_dirs=[base], interval_ms=150)
    collector.start()
    try:
        burst_files.run(base_dir=os.path.join(base, "burst"), count=10000, duration_s=30.0)
        port_scan.run(host="127.0.0.1", base_port=9001, connections_per_sec=200, duration_s=15.0)
        read_sensitive_dummy.run(base_dir=os.path.join(base, "fake"), duration_s=10.0)
        ransomware_like.run(base_dir=os.path.join(base, "rw"), files_count=3000, duration_s=15.0)
        cpu_bruteforce_sim.run(duration_s=10.0)
        while collector.writer.event_count < target_events:
            time.sleep(0.5)
    finally:
        collector.stop()
    return out


def clean_runs():
    try:
        shutil.rmtree("data/scenarios_run", ignore_errors=True)
    except Exception:
        pass


def main():
    parser = argparse.ArgumentParser(description="Générateur de datasets pour détection comportementale")
    parser.add_argument("--benign", type=int, default=0, help="Nombre minimum d'événements pour le dataset bénin")
    parser.add_argument("--malicious", type=int, default=0, help="Nombre minimum d'événements pour le dataset suspect")
    parser.add_argument("--clean", action="store_true", help="Nettoyer le répertoire de scénarios")
    # Compatibilité Jupyter: ignorer les arguments inconnus (ex. --f=...)
    args, _ = parser.parse_known_args()

    if args.clean:
        clean_runs()

    outputs = []
    if args.benign and args.benign > 0:
        outputs.append(generate_benign(args.benign))
    if args.malicious and args.malicious > 0:
        outputs.append(generate_malicious(args.malicious))

    for o in outputs:
        print(f"Dataset généré: {o}")


if __name__ == "__main__":
    main()

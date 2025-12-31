import argparse
import json
import os
import threading
import time
from queue import Queue
from typing import List, Optional

import psutil
from watchdog.observers.polling import PollingObserver
from watchdog.events import FileSystemEventHandler, FileSystemEvent


class EventWriter:
    def __init__(self, output_path: str):
        self.output_path = output_path
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        self.queue: Queue = Queue()
        self._stop = threading.Event()
        self.event_count = 0
        self._writer_thread = threading.Thread(target=self._run, daemon=True)

    def start(self):
        self._writer_thread.start()

    def stop(self):
        self._stop.set()
        self._writer_thread.join(timeout=5)

    def write(self, event: dict):
        self.queue.put(event)

    def _run(self):
        with open(self.output_path, "a", encoding="utf-8") as f:
            while not (self._stop.is_set() and self.queue.empty()):
                try:
                    item = self.queue.get(timeout=0.2)
                except Exception:
                    continue
                f.write(json.dumps(item, ensure_ascii=False) + "\n")
                self.event_count += 1


class FSHandler(FileSystemEventHandler):
    def __init__(self, writer: EventWriter, root_dirs: List[str]):
        super().__init__()
        self.writer = writer
        self.root_dirs = root_dirs

    def _emit(self, event: FileSystemEvent, action: str, extra: Optional[dict] = None):
        now_ms = int(time.time() * 1000)
        payload = {
            "ts_ms": now_ms,
            "type": "file",
            "action": action,
            "path": event.src_path,
        }
        if extra:
            payload.update(extra)
        self.writer.write(payload)

    def on_created(self, event: FileSystemEvent):
        self._emit(event, "create")

    def on_deleted(self, event: FileSystemEvent):
        self._emit(event, "delete")

    def on_modified(self, event: FileSystemEvent):
        self._emit(event, "modify")

    def on_moved(self, event: FileSystemEvent):
        self._emit(event, "move", {"dest_path": getattr(event, "dest_path", None)})


class BehaviorCollector:
    def __init__(self, output_path: str, watch_dirs: List[str], interval_ms: int = 500, track_process_io: bool = True):
        self.output_path = output_path
        self.watch_dirs = watch_dirs
        self.interval_ms = max(50, interval_ms)
        self.track_process_io = track_process_io
        self.writer = EventWriter(output_path)
        self._stop = threading.Event()

        # Utilise PollingObserver pour une compatibilité maximale (évite certains problèmes Anaconda/Win)
        self._observer = PollingObserver()
        self._fs_handler = FSHandler(self.writer, watch_dirs)

        self._process_thread = threading.Thread(target=self._collect_process_metrics, daemon=True)
        self._network_thread = threading.Thread(target=self._collect_network_metrics, daemon=True)
        self._process_io_thread = threading.Thread(target=self._collect_process_io_metrics, daemon=True) if track_process_io else None

        # Cache pour les IO précédents par processus
        self._last_io_counters = {}

    def start(self):
        self.writer.start()
        for d in self.watch_dirs:
            os.makedirs(d, exist_ok=True)
            self._observer.schedule(self._fs_handler, d, recursive=True)
        self._observer.start()
        self._process_thread.start()
        self._network_thread.start()
        if self._process_io_thread:
            self._process_io_thread.start()

    def stop(self):
        self._stop.set()
        try:
            self._observer.stop()
            self._observer.join(timeout=5)
        except Exception:
            pass
        self.writer.stop()

    def _collect_process_metrics(self):
        last_disk = psutil.disk_io_counters()
        while not self._stop.is_set():
            vm = psutil.virtual_memory()
            cpu = psutil.cpu_percent(interval=None)
            disk = psutil.disk_io_counters()
            procs = []
            try:
                procs = [psutil.Process(pid) for pid in psutil.pids()]
            except Exception:
                procs = []
            threads_total = 0
            for p in procs:
                try:
                    threads_total += p.num_threads()
                except Exception:
                    continue

            read_bytes_delta = max(0, disk.read_bytes - last_disk.read_bytes)
            write_bytes_delta = max(0, disk.write_bytes - last_disk.write_bytes)
            last_disk = disk

            now_ms = int(time.time() * 1000)
            event = {
                "ts_ms": now_ms,
                "type": "process",
                "cpu_percent": cpu,
                "ram_used_bytes": int(vm.used),
                "io_read_bytes": int(read_bytes_delta),
                "io_write_bytes": int(write_bytes_delta),
                "threads_total": int(threads_total),
            }
            self.writer.write(event)
            time.sleep(self.interval_ms / 1000.0)

    def _collect_network_metrics(self):
        while not self._stop.is_set():
            tcp_conns = []
            udp_conns = []
            try:
                tcp_conns = psutil.net_connections(kind="tcp")
            except Exception:
                tcp_conns = []
            try:
                udp_conns = psutil.net_connections(kind="udp")
            except Exception:
                udp_conns = []
            outgoing = []
            for c in tcp_conns:
                try:
                    if c.raddr and c.status not in {"LISTEN"}:
                        outgoing.append(c)
                except Exception:
                    continue
            for c in udp_conns:
                try:
                    if c.raddr:
                        outgoing.append(c)
                except Exception:
                    continue

            ports = [c.raddr.port for c in outgoing if c.raddr]
            addrs = [getattr(c.raddr, "ip", None) or (c.raddr[0] if isinstance(c.raddr, tuple) else None) for c in outgoing if c.raddr]
            addrs = [a for a in addrs if a]
            now_ms = int(time.time() * 1000)
            event = {
                "ts_ms": now_ms,
                "type": "network",
                "outgoing_count": len(outgoing),
                "remote_ports": ports,
                "distinct_remote_addrs": list(sorted(set(addrs))),
            }
            self.writer.write(event)
            time.sleep(self.interval_ms / 1000.0)

    def _collect_process_io_metrics(self):
        """
        Collecte les métriques IO par processus (lecture/écriture).
        Permet de détecter les processus ayant une activité IO anormale.
        """
        while not self._stop.is_set():
            now_ms = int(time.time() * 1000)
            suspicious_io_count = 0
            total_read_delta = 0
            total_write_delta = 0

            for p in psutil.process_iter(['pid', 'name', 'io_counters']):
                try:
                    pid = p.info['pid']
                    name = p.info['name']
                    io = p.info['io_counters']

                    if io is None:
                        continue

                    # Calcul des deltas IO par processus
                    last_io = self._last_io_counters.get(pid, None)
                    if last_io:
                        read_delta = max(0, io.read_bytes - last_io.read_bytes)
                        write_delta = max(0, io.write_bytes - last_io.write_bytes)

                        # Détection d'activité IO suspecte (> 1MB/s en lecture)
                        interval_s = self.interval_ms / 1000.0
                        read_rate = read_delta / interval_s if interval_s > 0 else 0
                        write_rate = write_delta / interval_s if interval_s > 0 else 0

                        if read_rate > 1_000_000 or write_rate > 1_000_000:  # > 1 MB/s
                            suspicious_io_count += 1

                        total_read_delta += read_delta
                        total_write_delta += write_delta

                    # Mise à jour du cache
                    self._last_io_counters[pid] = io

                except (psutil.NoSuchProcess, psutil.AccessDenied, AttributeError):
                    continue

            # Écriture de l'événement agrégé
            event = {
                "ts_ms": now_ms,
                "type": "process_io",
                "suspicious_io_count": suspicious_io_count,
                "total_read_bytes": int(total_read_delta),
                "total_write_bytes": int(total_write_delta),
            }
            self.writer.write(event)

            # Nettoyage du cache (garde seulement les processus actifs)
            if len(self._last_io_counters) > 1000:
                active_pids = set(p.pid for p in psutil.process_iter(['pid']))
                self._last_io_counters = {pid: io for pid, io in self._last_io_counters.items() if pid in active_pids}

            time.sleep(self.interval_ms / 1000.0)


def main():
    parser = argparse.ArgumentParser(description="Behavior collector agent")
    parser.add_argument("--output", required=True, help="Chemin du fichier JSONL de sortie")
    parser.add_argument("--watch-dir", action="append", default=["."], help="Répertoire à surveiller (multi)")
    parser.add_argument("--interval-ms", type=int, default=500, help="Intervalle d'échantillonnage en ms")
    args = parser.parse_args()

    collector = BehaviorCollector(output_path=args.output, watch_dirs=args.watch_dir, interval_ms=args.interval_ms)
    try:
        collector.start()
        while True:
            time.sleep(0.5)
    except KeyboardInterrupt:
        pass
    finally:
        collector.stop()


if __name__ == "__main__":
    main()

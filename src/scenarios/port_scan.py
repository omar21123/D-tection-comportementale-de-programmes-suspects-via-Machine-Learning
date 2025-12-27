import socket
import threading
import time


def _server(host: str, port: int, stop_evt: threading.Event):
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind((host, port))
    s.listen(1024)
    s.settimeout(0.2)
    while not stop_evt.is_set():
        try:
            conn, _ = s.accept()
            try:
                conn.close()
            except Exception:
                pass
        except Exception:
            continue
    try:
        s.close()
    except Exception:
        pass


def run(host: str = "127.0.0.1", base_port: int = 9000, connections_per_sec: int = 200, duration_s: float = 20.0):
    stop_evt = threading.Event()
    srv = threading.Thread(target=_server, args=(host, base_port, stop_evt), daemon=True)
    srv.start()

    start = time.time()
    sockets = []
    try:
        while time.time() - start < duration_s:
            batch = []
            for _ in range(connections_per_sec):
                s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
                s.settimeout(0.2)
                try:
                    s.connect((host, base_port))
                except Exception:
                    pass
                batch.append(s)
            sockets.extend(batch)
            time.sleep(1.0)
    finally:
        for s in sockets:
            try:
                s.close()
            except Exception:
                pass
        stop_evt.set()
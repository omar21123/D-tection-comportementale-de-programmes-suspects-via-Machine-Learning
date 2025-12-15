import os
import socket
import time
from pathlib import Path


def run(base_dir: str, duration_s: float = 20.0):
    Path(base_dir).mkdir(parents=True, exist_ok=True)

    start = time.time()
    i = 0
    while time.time() - start < duration_s:
        fname = os.path.join(base_dir, f"note_{i}.txt")
        with open(fname, "w", encoding="utf-8") as f:
            f.write("Une petite note bénigne.\n")

        with open(fname, "r", encoding="utf-8") as f:
            _ = f.read()

        if i % 5 == 0:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(0.5)
            try:
                s.connect(("127.0.0.1", 6553))
            except Exception:
                pass
            finally:
                try:
                    s.close()
                except Exception:
                    pass

        if i % 7 == 0:
            old = fname
            new = os.path.join(base_dir, f"note_{i}_renamed.txt")
            try:
                os.replace(old, new)
            except Exception:
                pass

        i += 1
        time.sleep(0.05)
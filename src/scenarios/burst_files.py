import os
import time
from pathlib import Path


def run(base_dir: str, count: int = 10000, duration_s: float = 30.0):
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    start = time.time()
    for i in range(count):
        fname = os.path.join(base_dir, f"burst_{i}.dat")
        try:
            with open(fname, "wb") as f:
                f.write(b"x" * 64)
        except Exception:
            pass
        if i % 250 == 0:
            if time.time() - start > duration_s:
                break
    for i in range(count):
        fname = os.path.join(base_dir, f"burst_{i}.dat")
        try:
            os.remove(fname)
        except Exception:
            pass
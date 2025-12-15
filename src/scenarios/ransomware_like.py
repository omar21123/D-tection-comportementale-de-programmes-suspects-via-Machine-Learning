import os
import secrets
import time
from pathlib import Path


def run(base_dir: str, files_count: int = 5000, duration_s: float = 20.0):
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    files = []
    for i in range(files_count):
        p = os.path.join(base_dir, f"small_{i}.bin")
        with open(p, "wb") as f:
            f.write(secrets.token_bytes(256))
        files.append(p)

    start = time.time()
    i = 0
    while time.time() - start < duration_s:
        p = files[i % len(files)]
        try:
            with open(p, "wb") as f:
                f.write(secrets.token_bytes(256))
        except Exception:
            pass
        i += 1
        if i % 100 == 0:
            time.sleep(0.01)
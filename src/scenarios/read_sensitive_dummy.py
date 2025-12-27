import os
import time
from pathlib import Path


def run(base_dir: str, duration_s: float = 20.0):
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    target = os.path.join(base_dir, "fake_passwd.txt")
    with open(target, "w", encoding="utf-8") as f:
        f.write("root:x:0:0:root:/root:/bin/bash\nuser:x:1000:1000:user:/home/user:/bin/bash\n")

    start = time.time()
    i = 0
    while time.time() - start < duration_s:
        with open(target, "r", encoding="utf-8") as f:
            _ = f.read()
        i += 1
        time.sleep(0.005)
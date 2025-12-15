import time


def run(duration_s: float = 20.0):
    start = time.time()
    x = 1
    while time.time() - start < duration_s:
        x = (x * 1103515245 + 12345) % (2**31)
        if x % 100000 == 0:
            time.sleep(0.001)
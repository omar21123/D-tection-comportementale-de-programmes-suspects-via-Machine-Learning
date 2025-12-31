import os
import time
from pathlib import Path


def run(base_dir: str, duration_s: float = 20.0):
    """
    Simule un comportement suspect de lecture répétée d'un fichier sensible.
    AMÉLIORATION: Génère maintenant des événements 'modify' détectables par watchdog
    en alternant lecture et modification du fichier.
    """
    Path(base_dir).mkdir(parents=True, exist_ok=True)
    fake_dir = os.path.join(base_dir, "fake")
    Path(fake_dir).mkdir(parents=True, exist_ok=True)
    target = os.path.join(fake_dir, "fake_passwd.txt")

    # Création initiale du fichier sensible
    with open(target, "w", encoding="utf-8") as f:
        f.write("root:x:0:0:root:/root:/bin/bash\nuser:x:1000:1000:user:/home/user:/bin/bash\n")

    start = time.time()
    i = 0
    while time.time() - start < duration_s:
        # LECTURE du fichier sensible
        with open(target, "r", encoding="utf-8") as f:
            content = f.read()

        # MODIFICATION pour générer un événement watchdog détectable
        # (simule un comportement suspect qui lit ET modifie)
        with open(target, "w", encoding="utf-8") as f:
            f.write(content)  # Réécriture du même contenu

        i += 1
        time.sleep(0.005)  # ~200 lectures/modifications par seconde

    print(f"[read_sensitive_dummy] {i} lectures répétées en {duration_s}s ({i/duration_s:.1f}/s)")
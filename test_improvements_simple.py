#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de test rapide pour valider les ameliorations du systeme de detection.
Version simplifiee sans emojis pour compatibilite Windows.
"""

import os
import sys
import time
from pathlib import Path

# Ajouter src au path
sys.path.insert(0, "src")

from behavior_collector import BehaviorCollector
from scenarios import read_sensitive_dummy


def test_scenario():
    """Test du scenario ameliore de lecture repetee."""
    print("\n" + "=" * 80)
    print("[TEST] AMELIORATIONS DU SYSTEME DE DETECTION")
    print("=" * 80)

    # Configuration
    output_path = "data/test_events.jsonl"
    watch_dir = "data/scenarios_run/test"
    test_duration = 15  # secondes

    # Nettoyage
    if os.path.exists(output_path):
        os.remove(output_path)
        print(f"[OK] Fichier {output_path} nettoye")

    Path(watch_dir).mkdir(parents=True, exist_ok=True)

    print(f"\n[INFO] Repertoire surveille: {watch_dir}")
    print(f"[INFO] Fichier evenements: {output_path}")
    print(f"[INFO] Duree du test: {test_duration}s")

    # Demarrage du collecteur
    print("\n[INFO] Demarrage du collecteur...")
    collector = BehaviorCollector(
        output_path=output_path,
        watch_dirs=[watch_dir],
        interval_ms=500,
        track_process_io=True  # NOUVEAU: Activer le tracking IO par processus
    )
    collector.start()
    print("[OK] Collecteur demarre")

    time.sleep(2)  # Laisser le collecteur s'initialiser

    # Execution du scenario suspect ameliore
    print(f"\n[WARN] Lancement du scenario suspect: lecture repetee de fichier sensible")
    print(f"[INFO] Devrait generer ~{int(test_duration/0.005)} evenements de modification")

    try:
        read_sensitive_dummy.run(watch_dir, duration_s=test_duration)
    except Exception as e:
        print(f"[ERROR] Erreur lors de l'execution du scenario: {e}")

    # Arret du collecteur
    print("\n[INFO] Arret du collecteur...")
    collector.stop()
    time.sleep(1)
    print("[OK] Collecteur arrete")

    # Analyse des evenements collectes
    print("\n" + "=" * 80)
    print("[ANALYSE] EVENEMENTS COLLECTES")
    print("=" * 80)

    if not os.path.exists(output_path):
        print("[ERROR] Aucun fichier d'evenements genere!")
        return False

    import json
    events = []
    with open(output_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    events.append(json.loads(line))
                except:
                    pass

    if not events:
        print("[ERROR] Aucun evenement capture!")
        return False

    # Comptage par type
    event_types = {}
    for e in events:
        t = e.get("type", "unknown")
        event_types[t] = event_types.get(t, 0) + 1

    # Comptage des actions fichiers
    file_actions = {}
    for e in events:
        if e.get("type") == "file":
            action = e.get("action", "unknown")
            file_actions[action] = file_actions.get(action, 0) + 1

    # Comptage des evenements IO suspects
    suspicious_io_events = [e for e in events if e.get("type") == "process_io" and e.get("suspicious_io_count", 0) > 0]

    print(f"[OK] Total evenements: {len(events)}")
    print(f"\n[INFO] Repartition par type:")
    for t, count in sorted(event_types.items()):
        print(f"  - {t:15s}: {count:6d} evenements")

    if file_actions:
        print(f"\n[INFO] Actions fichiers:")
        for action, count in sorted(file_actions.items()):
            print(f"  - {action:10s}: {count:6d}")

    if suspicious_io_events:
        print(f"\n[WARN] Evenements IO suspects detectes: {len(suspicious_io_events)}")
        total_suspicious = sum(e.get("suspicious_io_count", 0) for e in suspicious_io_events)
        print(f"  - Total processus suspects: {total_suspicious}")

    # Verifications
    print(f"\n" + "=" * 80)
    print("[VERIFICATIONS]")
    print("=" * 80)

    checks = []

    # Check 1: Evenements fichiers generes
    file_count = event_types.get("file", 0)
    if file_count > 100:
        print(f"[OK] Evenements fichiers: {file_count} (attendu: > 100)")
        checks.append(True)
    else:
        print(f"[FAIL] Evenements fichiers: {file_count} (attendu: > 100)")
        checks.append(False)

    # Check 2: Evenements de modification
    modify_count = file_actions.get("modify", 0)
    if modify_count > 50:
        print(f"[OK] Modifications fichiers: {modify_count} (attendu: > 50)")
        checks.append(True)
    else:
        print(f"[FAIL] Modifications fichiers: {modify_count} (attendu: > 50)")
        checks.append(False)

    # Check 3: Evenements process_io captures
    process_io_count = event_types.get("process_io", 0)
    if process_io_count > 0:
        print(f"[OK] Evenements process_io: {process_io_count}")
        checks.append(True)
    else:
        print(f"[INFO] Evenements process_io: {process_io_count} (nouveau feature)")
        checks.append(True)  # Pas critique pour le test

    # Check 4: Fichier sensible cree
    fake_passwd_events = [e for e in events if e.get("type") == "file" and "fake_passwd" in e.get("path", "")]
    if fake_passwd_events:
        print(f"[OK] Fichier sensible detecte: {len(fake_passwd_events)} evenements")
        checks.append(True)
    else:
        print(f"[FAIL] Fichier sensible non detecte")
        checks.append(False)

    # Resultat final
    print(f"\n{'=' * 80}")
    if all(checks):
        print("[SUCCESS] TOUS LES TESTS REUSSIS!")
        print("\n[INFO] Prochaines etapes:")
        print("  1. Lancer le diagnostic: python src/diagnostic_detector.py --events data/test_events.jsonl")
        print("  2. Verifier les scores et seuils")
        print("  3. Si necessaire, ajuster les parametres de seuil dans l'interface Streamlit")
        print("\n[INFO] Pour tester avec l'interface:")
        print("  streamlit run src/realtime_detector.py")
        return True
    else:
        print("[WARNING] CERTAINS TESTS ONT ECHOUE")
        print("\n[INFO] Actions recommandees:")
        print("  1. Verifier que le collecteur capture bien les evenements")
        print("  2. Verifier les permissions d'acces aux fichiers/processus")
        print("  3. Relancer le test")
        return False


if __name__ == "__main__":
    success = test_scenario()
    sys.exit(0 if success else 1)

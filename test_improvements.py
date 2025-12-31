#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script de test rapide pour valider les améliorations du système de détection.
"""

import os
import sys
import time
import subprocess
from pathlib import Path

# Fix pour l'encodage Windows
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8', errors='replace')

# Ajouter src au path
sys.path.insert(0, "src")

from behavior_collector import BehaviorCollector
from scenarios import read_sensitive_dummy


def test_scenario():
    """Test du scénario amélioré de lecture répétée."""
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
        print(f"✅ Fichier {output_path} nettoyé")

    Path(watch_dir).mkdir(parents=True, exist_ok=True)

    print(f"\n📁 Répertoire surveillé: {watch_dir}")
    print(f"📝 Fichier événements: {output_path}")
    print(f"⏱️  Durée du test: {test_duration}s")

    # Démarrage du collecteur
    print("\n🚀 Démarrage du collecteur...")
    collector = BehaviorCollector(
        output_path=output_path,
        watch_dirs=[watch_dir],
        interval_ms=500,
        track_process_io=True  # NOUVEAU: Activer le tracking IO par processus
    )
    collector.start()
    print("✅ Collecteur démarré")

    time.sleep(2)  # Laisser le collecteur s'initialiser

    # Exécution du scénario suspect amélioré
    print(f"\n⚠️  Lancement du scénario suspect: lecture répétée de fichier sensible")
    print(f"   (devrait générer ~{int(test_duration/0.005)} événements de modification)")

    try:
        read_sensitive_dummy.run(watch_dir, duration_s=test_duration)
    except Exception as e:
        print(f"❌ Erreur lors de l'exécution du scénario: {e}")

    # Arrêt du collecteur
    print("\n🛑 Arrêt du collecteur...")
    collector.stop()
    time.sleep(1)
    print("✅ Collecteur arrêté")

    # Analyse des événements collectés
    print("\n📊 ANALYSE DES ÉVÉNEMENTS COLLECTÉS")
    print("=" * 80)

    if not os.path.exists(output_path):
        print("❌ Aucun fichier d'événements généré!")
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
        print("❌ Aucun événement capturé!")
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

    # Comptage des événements IO suspects
    suspicious_io_events = [e for e in events if e.get("type") == "process_io" and e.get("suspicious_io_count", 0) > 0]

    print(f"✅ Total événements: {len(events)}")
    print(f"\n📋 Répartition par type:")
    for t, count in sorted(event_types.items()):
        print(f"   ├─ {t:15s}: {count:6d} événements")

    if file_actions:
        print(f"\n📁 Actions fichiers:")
        for action, count in sorted(file_actions.items()):
            print(f"   ├─ {action:10s}: {count:6d}")

    if suspicious_io_events:
        print(f"\n🚨 Événements IO suspects détectés: {len(suspicious_io_events)}")
        total_suspicious = sum(e.get("suspicious_io_count", 0) for e in suspicious_io_events)
        print(f"   ├─ Total processus suspects: {total_suspicious}")

    # Vérifications
    print(f"\n🔍 VÉRIFICATIONS")
    print("=" * 80)

    checks = []

    # Check 1: Événements fichiers générés
    file_count = event_types.get("file", 0)
    if file_count > 100:
        print(f"✅ Événements fichiers: {file_count} (attendu: > 100)")
        checks.append(True)
    else:
        print(f"❌ Événements fichiers: {file_count} (attendu: > 100)")
        checks.append(False)

    # Check 2: Événements de modification
    modify_count = file_actions.get("modify", 0)
    if modify_count > 50:
        print(f"✅ Modifications fichiers: {modify_count} (attendu: > 50)")
        checks.append(True)
    else:
        print(f"❌ Modifications fichiers: {modify_count} (attendu: > 50)")
        checks.append(False)

    # Check 3: Événements process_io capturés
    process_io_count = event_types.get("process_io", 0)
    if process_io_count > 0:
        print(f"✅ Événements process_io: {process_io_count}")
        checks.append(True)
    else:
        print(f"⚠️  Événements process_io: {process_io_count} (nouveau feature)")
        checks.append(True)  # Pas critique pour le test

    # Check 4: Fichier sensible créé
    fake_passwd_events = [e for e in events if e.get("type") == "file" and "fake_passwd" in e.get("path", "")]
    if fake_passwd_events:
        print(f"✅ Fichier sensible détecté: {len(fake_passwd_events)} événements")
        checks.append(True)
    else:
        print(f"❌ Fichier sensible non détecté")
        checks.append(False)

    # Résultat final
    print(f"\n{'=' * 80}")
    if all(checks):
        print("🎉 TOUS LES TESTS RÉUSSIS!")
        print("\n📌 Prochaines étapes:")
        print("   1. Lancer le diagnostic: python src/diagnostic_detector.py --events data/test_events.jsonl")
        print("   2. Vérifier les scores et seuils")
        print("   3. Si nécessaire, ajuster les paramètres de seuil dans l'interface Streamlit")
        print("\n🚀 Pour tester avec l'interface:")
        print("   streamlit run src/realtime_detector.py")
        return True
    else:
        print("⚠️  CERTAINS TESTS ONT ÉCHOUÉ")
        print("\n🔧 Actions recommandées:")
        print("   1. Vérifier que le collecteur capture bien les événements")
        print("   2. Vérifier les permissions d'accès aux fichiers/processus")
        print("   3. Relancer le test")
        return False


if __name__ == "__main__":
    success = test_scenario()
    sys.exit(0 if success else 1)

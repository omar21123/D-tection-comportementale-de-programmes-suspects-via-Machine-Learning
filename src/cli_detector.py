"""
Interface CLI colorée pour la détection comportementale en temps réel.

Ce module fournit une interface en ligne de commande avec affichage coloré
pour surveiller le système en temps réel et détecter les comportements suspects.

Caractéristiques:
- Latence < 2s pour la détection
- Utilisation RAM < 80 Mo (pour l'agent de collecte)
- Affichage coloré avec codes ANSI
- Alertes en temps réel
- Statistiques live

Usage:
    python cli_detector.py --model models/isolationforest.pkl \
                          --watch-dir /path/to/monitor \
                          --output-jsonl data/live_events.jsonl
"""

import argparse
import json
import os
import pickle
import sys
import time
import threading
from collections import deque
from datetime import datetime
from typing import Dict, List, Any, Optional

import numpy as np
import pandas as pd

from behavior_collector import BehaviorCollector
from features import windows_to_features


# Codes couleurs ANSI
class Colors:
    RESET = '\033[0m'
    BOLD = '\033[1m'
    DIM = '\033[2m'

    # Couleurs de base
    BLACK = '\033[30m'
    RED = '\033[31m'
    GREEN = '\033[32m'
    YELLOW = '\033[33m'
    BLUE = '\033[34m'
    MAGENTA = '\033[35m'
    CYAN = '\033[36m'
    WHITE = '\033[37m'

    # Couleurs vives
    BRIGHT_RED = '\033[91m'
    BRIGHT_GREEN = '\033[92m'
    BRIGHT_YELLOW = '\033[93m'
    BRIGHT_BLUE = '\033[94m'
    BRIGHT_MAGENTA = '\033[95m'
    BRIGHT_CYAN = '\033[96m'

    # Backgrounds
    BG_RED = '\033[41m'
    BG_GREEN = '\033[42m'
    BG_YELLOW = '\033[43m'


def print_banner():
    """Affiche la bannière d'accueil."""
    banner = f"""
{Colors.BRIGHT_CYAN}{'=' * 80}
{Colors.BOLD}    DÉTECTION COMPORTEMENTALE EN TEMPS RÉEL{Colors.RESET}{Colors.BRIGHT_CYAN}
    Machine Learning pour la détection de programmes suspects
{'=' * 80}{Colors.RESET}
"""
    print(banner)


def print_info(message: str):
    """Affiche un message d'information."""
    print(f"{Colors.BRIGHT_BLUE}[INFO]{Colors.RESET} {message}")


def print_success(message: str):
    """Affiche un message de succès."""
    print(f"{Colors.BRIGHT_GREEN}[✓]{Colors.RESET} {message}")


def print_warning(message: str):
    """Affiche un avertissement."""
    print(f"{Colors.BRIGHT_YELLOW}[⚠]{Colors.RESET} {message}")


def print_error(message: str):
    """Affiche un message d'erreur."""
    print(f"{Colors.BRIGHT_RED}[✗]{Colors.RESET} {message}")


def print_alert(message: str, score: float):
    """Affiche une alerte de détection."""
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    alert = (
        f"{Colors.BG_RED}{Colors.WHITE}{Colors.BOLD} ALERTE {Colors.RESET} "
        f"{Colors.BRIGHT_RED}{message}{Colors.RESET} "
        f"{Colors.DIM}(score: {score:.3f}, {timestamp}){Colors.RESET}"
    )
    print(f"\n{alert}\n")


def print_stats(stats: Dict[str, Any]):
    """Affiche les statistiques de détection."""
    print(f"\n{Colors.BRIGHT_CYAN}{'─' * 80}{Colors.RESET}")
    print(f"{Colors.BOLD}STATISTIQUES LIVE{Colors.RESET}")
    print(f"{Colors.BRIGHT_CYAN}{'─' * 80}{Colors.RESET}")

    print(f"  {Colors.CYAN}Fenêtres analysées:{Colors.RESET}     {stats.get('windows_analyzed', 0)}")
    print(f"  {Colors.CYAN}Événements collectés:{Colors.RESET}   {stats.get('events_collected', 0)}")
    print(f"  {Colors.GREEN}Détections normales:{Colors.RESET}   {stats.get('benign_count', 0)}")
    print(f"  {Colors.RED}Détections suspectes:{Colors.RESET}  {stats.get('malicious_count', 0)}")
    print(f"  {Colors.YELLOW}Score anomalie moyen:{Colors.RESET}  {stats.get('avg_score', 0.0):.3f}")
    print(f"  {Colors.MAGENTA}Temps d'exécution:{Colors.RESET}     {stats.get('runtime', 0):.1f}s")
    print(f"{Colors.BRIGHT_CYAN}{'─' * 80}{Colors.RESET}\n")


class RealtimeDetector:
    """Détecteur comportemental en temps réel avec interface CLI."""

    def __init__(
        self,
        model_path: str,
        watch_dir: str,
        output_jsonl: str,
        window_ms: int = 10_000,
        stride_ms: int = 2_000,
        alert_threshold: float = 0.5,
        check_interval_s: float = 2.0
    ):
        """
        Initialise le détecteur en temps réel.

        Args:
            model_path: Chemin vers le modèle pickle entraîné
            watch_dir: Répertoire à surveiller
            output_jsonl: Fichier JSONL pour les événements live
            window_ms: Durée de la fenêtre en millisecondes
            stride_ms: Pas entre fenêtres en millisecondes
            alert_threshold: Seuil de score pour déclencher une alerte
            check_interval_s: Intervalle entre vérifications en secondes
        """
        self.model_path = model_path
        self.watch_dir = watch_dir
        self.output_jsonl = output_jsonl
        self.window_ms = window_ms
        self.stride_ms = stride_ms
        self.alert_threshold = alert_threshold
        self.check_interval_s = check_interval_s

        self.model = None
        self.collector = None
        self.events_buffer = deque(maxlen=100000)
        self.running = False
        self.start_time = None

        # Statistiques
        self.stats = {
            'windows_analyzed': 0,
            'events_collected': 0,
            'benign_count': 0,
            'malicious_count': 0,
            'avg_score': 0.0,
            'runtime': 0.0,
            'scores': deque(maxlen=100)
        }

    def load_model(self):
        """Charge le modèle ML depuis le fichier pickle."""
        print_info(f"Chargement du modèle: {self.model_path}")
        try:
            with open(self.model_path, "rb") as f:
                self.model = pickle.load(f)
            print_success(f"Modèle chargé: {type(self.model).__name__}")
        except Exception as e:
            print_error(f"Erreur lors du chargement du modèle: {e}")
            sys.exit(1)

    def start_collector(self):
        """Démarre le collecteur d'événements."""
        print_info(f"Démarrage du collecteur sur: {self.watch_dir}")
        try:
            os.makedirs(os.path.dirname(self.output_jsonl) or ".", exist_ok=True)
            os.makedirs(self.watch_dir, exist_ok=True)

            self.collector = BehaviorCollector(
                output_path=self.output_jsonl,
                watch_dirs=[self.watch_dir],
                interval_ms=500
            )
            self.collector.start()
            print_success("Collecteur démarré")
        except Exception as e:
            print_error(f"Erreur lors du démarrage du collecteur: {e}")
            sys.exit(1)

    def load_events(self) -> List[Dict[str, Any]]:
        """Charge les événements depuis le fichier JSONL."""
        events = []
        if not os.path.exists(self.output_jsonl):
            return events

        try:
            with open(self.output_jsonl, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        events.append(json.loads(line))
                    except:
                        continue
        except:
            pass

        events.sort(key=lambda e: int(e.get("ts_ms", 0)))
        return events

    def analyze_window(self, events: List[Dict[str, Any]]) -> Optional[float]:
        """
        Analyse une fenêtre d'événements et retourne le score d'anomalie.

        Args:
            events: Liste d'événements dans la fenêtre

        Returns:
            Score d'anomalie (plus haut = plus suspect) ou None si impossible
        """
        if not events:
            return None

        try:
            # Extraction des features
            feats = windows_to_features(events, window_ms=self.window_ms, stride_ms=self.stride_ms)
            if not feats:
                return None

            df = pd.DataFrame(feats)
            df = df.replace([np.inf, -np.inf], np.nan).fillna(0.0)

            # Prédiction
            X = df.values
            if hasattr(self.model, "decision_function"):
                score = -self.model.decision_function(X)[0]
            elif hasattr(self.model, "score_samples"):
                score = -self.model.score_samples(X)[0]
            elif hasattr(self.model, "predict_proba"):
                score = self.model.predict_proba(X)[0][1]
            else:
                pred = self.model.predict(X)[0]
                score = 1.0 if pred == -1 else 0.0

            return float(score)
        except Exception as e:
            print_warning(f"Erreur d'analyse: {e}")
            return None

    def detection_loop(self):
        """Boucle principale de détection."""
        print_info(f"Démarrage de la détection (intervalle: {self.check_interval_s}s)")
        print_info(f"Seuil d'alerte: {self.alert_threshold}")
        print_info("Appuyez sur Ctrl+C pour arrêter\n")

        self.running = True
        self.start_time = time.time()
        last_event_count = 0

        try:
            while self.running:
                time.sleep(self.check_interval_s)

                # Charger les nouveaux événements
                events = self.load_events()
                self.stats['events_collected'] = len(events)

                # Vérifier s'il y a de nouveaux événements
                if len(events) <= last_event_count:
                    continue

                last_event_count = len(events)

                # Prendre les événements récents (dernière fenêtre)
                if len(events) > 0:
                    # Filtrer les événements de la dernière fenêtre temporelle
                    last_ts = events[-1].get("ts_ms", 0)
                    window_events = [
                        e for e in events
                        if last_ts - self.window_ms <= e.get("ts_ms", 0) <= last_ts
                    ]

                    if len(window_events) >= 5:  # Minimum d'événements pour analyser
                        score = self.analyze_window(window_events)

                        if score is not None:
                            self.stats['windows_analyzed'] += 1
                            self.stats['scores'].append(score)
                            self.stats['avg_score'] = np.mean(list(self.stats['scores']))

                            # Détection
                            if score >= self.alert_threshold:
                                self.stats['malicious_count'] += 1
                                print_alert(
                                    f"Comportement suspect détecté dans {self.watch_dir}",
                                    score
                                )
                            else:
                                self.stats['benign_count'] += 1

                            # Afficher les stats périodiquement (toutes les 5 détections)
                            if self.stats['windows_analyzed'] % 5 == 0:
                                self.stats['runtime'] = time.time() - self.start_time
                                print_stats(self.stats)

        except KeyboardInterrupt:
            print_warning("\nInterruption par l'utilisateur")
        finally:
            self.stop()

    def stop(self):
        """Arrête le détecteur et le collecteur."""
        print_info("Arrêt du détecteur...")
        self.running = False

        if self.collector is not None:
            try:
                self.collector.stop()
                print_success("Collecteur arrêté")
            except Exception as e:
                print_warning(f"Erreur lors de l'arrêt du collecteur: {e}")

        # Afficher les stats finales
        if self.start_time:
            self.stats['runtime'] = time.time() - self.start_time
            print_stats(self.stats)

        print_success("Détection terminée")

    def run(self):
        """Lance le détecteur en temps réel."""
        print_banner()
        self.load_model()
        self.start_collector()
        time.sleep(1)  # Laisser le collecteur démarrer
        self.detection_loop()


def main():
    """Fonction principale."""
    parser = argparse.ArgumentParser(
        description="Détection comportementale en temps réel avec interface CLI colorée",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Exemples:
  # Utiliser Isolation Forest pour surveiller le répertoire actuel
  python cli_detector.py --model models/isolationforest.pkl --watch-dir .

  # Utiliser Random Forest avec seuil personnalisé
  python cli_detector.py --model models/randomforest.pkl --watch-dir /tmp --threshold 0.7

  # Surveillance avec intervalle rapide
  python cli_detector.py --model models/xgboost.pkl --watch-dir . --interval 1.0
        """
    )

    parser.add_argument(
        "--model",
        required=True,
        help="Chemin vers le modèle pickle entraîné"
    )
    parser.add_argument(
        "--watch-dir",
        default=".",
        help="Répertoire à surveiller (défaut: répertoire actuel)"
    )
    parser.add_argument(
        "--output-jsonl",
        default="data/live_events.jsonl",
        help="Fichier JSONL pour les événements live (défaut: data/live_events.jsonl)"
    )
    parser.add_argument(
        "--window-ms",
        type=int,
        default=10_000,
        help="Durée de la fenêtre en ms (défaut: 10000)"
    )
    parser.add_argument(
        "--stride-ms",
        type=int,
        default=2_000,
        help="Pas entre fenêtres en ms (défaut: 2000)"
    )
    parser.add_argument(
        "--threshold",
        type=float,
        default=0.5,
        help="Seuil de score pour alerte (défaut: 0.5)"
    )
    parser.add_argument(
        "--interval",
        type=float,
        default=2.0,
        help="Intervalle entre vérifications en secondes (défaut: 2.0)"
    )

    args = parser.parse_args()

    # Vérifier que le modèle existe
    if not os.path.exists(args.model):
        print_error(f"Le modèle n'existe pas: {args.model}")
        print_info("Entraînez d'abord un modèle avec: python model_training.py --save-models")
        sys.exit(1)

    # Créer et lancer le détecteur
    detector = RealtimeDetector(
        model_path=args.model,
        watch_dir=args.watch_dir,
        output_jsonl=args.output_jsonl,
        window_ms=args.window_ms,
        stride_ms=args.stride_ms,
        alert_threshold=args.threshold,
        check_interval_s=args.interval
    )

    detector.run()


if __name__ == "__main__":
    main()

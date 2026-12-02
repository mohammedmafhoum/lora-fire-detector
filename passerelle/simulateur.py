#!/usr/bin/env python3
"""
Simule un nœud capteur LoRa pour faire la démo sans matériel.

Scénario : air normal -> chaleur qui monte -> feu (flamme + fumée)
-> extinction -> retour à la normale.

    python3 simulateur.py | python3 passerelle.py --sim
    python3 simulateur.py --intervalle 0.5 | python3 passerelle.py --sim
"""

import argparse
import json
import random
import sys
import time


def scenario():
    """Renvoie une liste de (temp, humidité, flamme, fumée)."""
    etapes = []
    t, h, s = 22.0, 45.0, 300
    for _ in range(8):                    # 1. normal
        etapes.append((t, h, 0, s))
    for _ in range(12):                   # 2. la chaleur monte, l'air sèche
        t += 3.0
        h = max(15.0, h - 2.5)
        s += 80
        etapes.append((t, h, 0, s))
    for _ in range(10):                   # 3. feu : flamme + fumée
        t = min(t + 2.0, 75.0)
        s = min(s + 400, 3800)
        etapes.append((t, 12.0, 1, s))
    for _ in range(25):                   # 4. la pompe agit, ça refroidit
        t = max(22.0, t - 2.5)
        h = min(45.0, h + 2.0)
        s = max(300, s - 200)
        etapes.append((t, h, 0, s))
    for _ in range(6):                    # 5. retour au calme
        etapes.append((22.0, 45.0, 0, 300))
    return etapes


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--id", default="zone1")
    p.add_argument("--intervalle", type=float, default=0.5,
                   help="secondes RÉELLES entre deux messages (vitesse de la démo)")
    p.add_argument("--pas", type=float, default=2.0,
                   help="secondes SIMULÉES entre deux messages (le vrai nœud "
                        "envoie toutes les 2 s en cas d'urgence)")
    args = p.parse_args()

    horloge = 0.0
    for n, (t, h, f, s) in enumerate(scenario()):
        horloge += args.pas
        paquet = {
            "ts": horloge,   # temps simulé, utilisé par passerelle.py --sim
            "data": {"id": args.id, "n": n,
                     "t": round(t + random.uniform(-0.3, 0.3), 1),
                     "h": round(h + random.uniform(-0.5, 0.5), 1),
                     "f": f, "s": s},
            "rssi": random.randint(-110, -85),
            "snr": round(random.uniform(-5, 9), 1),
        }
        print(json.dumps(paquet), flush=True)
        time.sleep(args.intervalle)


if __name__ == "__main__":
    try:
        main()
    except (KeyboardInterrupt, BrokenPipeError):
        sys.exit(0)

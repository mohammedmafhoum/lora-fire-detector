#!/usr/bin/env python3
"""
Passerelle Raspberry Pi : lit les messages LoRa reçus par l'ESP32 récepteur
(port série USB), décide du niveau de danger et commande sirène + pompe.

Utilisation :
    python3 passerelle.py --port /dev/ttyUSB0          # avec le vrai matériel
    python3 simulateur.py | python3 passerelle.py --sim  # démo sans matériel
"""

import argparse
import csv
import json
import os
import sys
import time

from actionneurs import Actionneurs
from logique import Detecteur, Mesure, Niveau

FICHIER_CSV = "mesures.csv"
COULEURS = {
    Niveau.NORMAL: "\033[32m",        # vert
    Niveau.ALERTE: "\033[33m",        # jaune
    Niveau.FEU: "\033[31m",           # rouge
    Niveau.FEU_CONFIRME: "\033[41m",  # fond rouge
}
RESET = "\033[0m"


def ouvrir_journal(chemin):
    nouveau = not os.path.exists(chemin)
    f = open(chemin, "a", newline="", encoding="utf-8")
    w = csv.writer(f)
    if nouveau:
        w.writerow(["horodatage", "id", "seq", "temp", "humidite", "flamme",
                    "fumee", "rssi", "snr", "niveau", "indices"])
    return f, w


def lire_lignes(args):
    """Générateur de lignes : stdin en simulation, port série sinon."""
    if args.sim:
        for ligne in sys.stdin:
            yield ligne
        return

    import serial  # pyserial
    with serial.Serial(args.port, args.baud, timeout=1) as port:
        while True:
            brut = port.readline()
            yield brut.decode("utf-8", errors="ignore") if brut else ""


def main():
    p = argparse.ArgumentParser(description="Passerelle détecteur de feu LoRa")
    p.add_argument("--port", default="/dev/ttyUSB0")
    p.add_argument("--baud", type=int, default=115200)
    p.add_argument("--sim", action="store_true",
                   help="lit les messages sur stdin, sans GPIO")
    p.add_argument("--csv", default=FICHIER_CSV)
    args = p.parse_args()

    detecteur = Detecteur()
    act = Actionneurs(simulation=args.sim)
    fichier, journal = ouvrir_journal(args.csv)
    print("Passerelle démarrée. Ctrl+C pour quitter.")

    try:
        horloge_sim = 0.0
        for ligne in lire_lignes(args):
            maintenant = horloge_sim if args.sim else time.time()
            ligne = ligne.strip()

            if ligne.startswith("{"):
                try:
                    paquet = json.loads(ligne)
                    m = Mesure.depuis_dict(paquet["data"])
                except (ValueError, KeyError, TypeError) as e:
                    print(f"  message ignoré ({e}) : {ligne[:60]}")
                    continue
                if args.sim:
                    # Le simulateur fournit son propre temps pour accélérer la démo
                    horloge_sim = float(paquet.get("ts", horloge_sim + 2.0))
                    maintenant = horloge_sim

                niveau, indices = detecteur.evaluer(m, maintenant)
                rssi, snr = paquet.get("rssi"), paquet.get("snr")
                print(f"{COULEURS[niveau]}{niveau.name:<13}{RESET} "
                      f"{m.id} #{m.n:<4} T={m.t:5.1f}°C H={m.h:4.1f}% "
                      f"flamme={m.f} fumée={m.s:<4} "
                      f"RSSI={rssi} dBm  {', '.join(indices)}")
                journal.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), m.id, m.n,
                                  m.t, m.h, m.f, m.s, rssi, snr, niveau.name,
                                  "|".join(indices)])
                fichier.flush()
            elif ligne:
                print(f"  [récepteur] {ligne}")

            act.verifier_bouton(maintenant)
            for nid in detecteur.verifier_silence(maintenant):
                print(f"{COULEURS[Niveau.ALERTE]}ALERTE{RESET} {nid} ne répond plus")

            act.appliquer(detecteur.niveau_global(), maintenant)
    except KeyboardInterrupt:
        pass
    finally:
        act.tout_couper()
        fichier.close()
        print("\nPasserelle arrêtée, sorties coupées.")


if __name__ == "__main__":
    main()

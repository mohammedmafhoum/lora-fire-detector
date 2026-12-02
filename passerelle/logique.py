"""
Logique de décision du détecteur de feu.

Ce module ne touche à aucun matériel : il reçoit des mesures et le temps
courant, et il renvoie un niveau de danger. C'est ce qui permet de le tester
sur n'importe quel ordinateur (voir tests/test_logique.py).
"""

from collections import deque
from dataclasses import dataclass, field
from enum import IntEnum

# --- Seuils (à ajuster après calibration) -----------------------------------
SEUIL_TEMP_ALERTE = 45.0   # °C : chaleur anormale
SEUIL_TEMP_FEU = 57.0      # °C : chaleur typique d'un feu proche
SEUIL_HUMIDITE = 20.0      # % : air très sec = risque accru
SEUIL_HAUSSE = 8.0         # °C/min : montée rapide de température
SEUIL_FUMEE = 2000         # valeur brute ADC du MQ-2 (0-4095)
DELAI_MUET = 60.0          # s : un nœud muet plus longtemps = alerte
FENETRE_HAUSSE = 30.0      # s : fenêtre de calcul de la hausse


class Niveau(IntEnum):
    NORMAL = 0
    ALERTE = 1
    FEU = 2
    FEU_CONFIRME = 3


@dataclass
class Mesure:
    id: str
    t: float          # température °C
    h: float          # humidité %
    f: int            # flamme détectée (0/1)
    s: int            # fumée, valeur brute MQ-2
    n: int = 0        # numéro de séquence

    @classmethod
    def depuis_dict(cls, d: dict) -> "Mesure":
        return cls(
            id=str(d["id"]),
            t=float(d["t"]),
            h=float(d["h"]),
            f=int(d.get("f", 0)),
            s=int(d.get("s", 0)),
            n=int(d.get("n", 0)),
        )


@dataclass
class EtatNoeud:
    """Mémoire d'un nœud capteur : historique et compteur de confirmation."""
    historique: deque = field(default_factory=lambda: deque(maxlen=120))
    dernier_contact: float = 0.0
    feux_consecutifs: int = 0
    niveau: Niveau = Niveau.NORMAL
    indices: list = field(default_factory=list)


def hausse_par_minute(historique, maintenant: float) -> float:
    """Pente de la température (°C/min) sur la dernière fenêtre.

    Régression linéaire (moindres carrés) : plus robuste au bruit du DHT22
    qu'une simple différence entre le premier et le dernier point, et la pente
    devient négative dès que ça refroidit.
    """
    points = [(ts, t) for ts, t in historique if maintenant - ts <= FENETRE_HAUSSE]
    if len(points) < 2 or points[-1][0] - points[0][0] < 5:
        return 0.0          # pas assez de recul pour être fiable
    n = len(points)
    mx = sum(p[0] for p in points) / n
    my = sum(p[1] for p in points) / n
    num = sum((x - mx) * (y - my) for x, y in points)
    den = sum((x - mx) ** 2 for x, _ in points)
    return num / den * 60.0 if den else 0.0


class Detecteur:
    """Évalue le niveau de danger pour chaque nœud."""

    def __init__(self):
        self.noeuds: dict[str, EtatNoeud] = {}

    def evaluer(self, m: Mesure, maintenant: float) -> tuple[Niveau, list[str]]:
        etat = self.noeuds.setdefault(m.id, EtatNoeud())
        etat.dernier_contact = maintenant
        etat.historique.append((maintenant, m.t))

        hausse = hausse_par_minute(etat.historique, maintenant)

        # Indices "forts" : chacun pointe vers un feu
        indices_feu = []
        if m.f:
            indices_feu.append("flamme")
        if m.t >= SEUIL_TEMP_FEU:
            indices_feu.append(f"temp {m.t:.0f}°C")
        if hausse >= SEUIL_HAUSSE:
            indices_feu.append(f"hausse {hausse:.0f}°C/min")
        if m.s >= SEUIL_FUMEE:
            indices_feu.append("fumée")

        # Indices "faibles" : conditions à surveiller
        indices_alerte = []
        if SEUIL_TEMP_ALERTE <= m.t < SEUIL_TEMP_FEU:
            indices_alerte.append(f"chaud {m.t:.0f}°C")
        if m.h <= SEUIL_HUMIDITE:
            indices_alerte.append(f"sec {m.h:.0f}%")

        # Il faut au moins 2 indices forts pour parler de feu :
        # un capteur IR seul peut réagir au soleil.
        if len(indices_feu) >= 2:
            etat.feux_consecutifs += 1
            niveau = Niveau.FEU_CONFIRME if etat.feux_consecutifs >= 2 else Niveau.FEU
        else:
            etat.feux_consecutifs = 0
            niveau = Niveau.ALERTE if (indices_feu or indices_alerte) else Niveau.NORMAL

        etat.niveau = niveau
        etat.indices = indices_feu + indices_alerte
        return niveau, etat.indices

    def verifier_silence(self, maintenant: float) -> list[str]:
        """Passe en ALERTE les nœuds qui ne parlent plus. Renvoie leurs ids."""
        muets = []
        for nid, etat in self.noeuds.items():
            if maintenant - etat.dernier_contact > DELAI_MUET:
                if etat.niveau < Niveau.ALERTE:
                    etat.niveau = Niveau.ALERTE
                etat.indices = ["nœud muet"]
                muets.append(nid)
        return muets

    def niveau_global(self) -> Niveau:
        if not self.noeuds:
            return Niveau.NORMAL
        return max(e.niveau for e in self.noeuds.values())

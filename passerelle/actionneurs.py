"""
Commande de la sirène et de la pompe.

Sur le Raspberry Pi on utilise gpiozero. Sur un ordinateur normal (mode --sim),
on utilise des sorties factices qui affichent ce qu'elles feraient.
"""

from logique import Niveau

# Broches BCM du Raspberry Pi
PIN_SIRENE = 17
PIN_POMPE = 27
PIN_BOUTON = 22

POMPE_MIN = 30.0      # s : une fois lancée, la pompe tourne au moins 30 s
POMPE_MAX = 300.0     # s : sécurité, jamais plus de 5 min d'affilée
DUREE_ARRET = 300.0   # s : le bouton coupe tout pendant 5 min


class SortieFactice:
    """Imite gpiozero.DigitalOutputDevice pour tester sans Raspberry Pi."""

    def __init__(self, nom):
        self.nom = nom
        self.etat = "off"

    def _changer(self, etat):
        if etat != self.etat:
            print(f"    [{self.nom}] {self.etat} -> {etat}")
            self.etat = etat

    def on(self):
        self._changer("on")

    def off(self):
        self._changer("off")

    def blink(self, on_time=0.3, off_time=0.7):
        self._changer("bips")


class Actionneurs:
    def __init__(self, simulation=False, active_low=True):
        self.arret_jusqua = 0.0
        self.pompe_depuis = None
        self.pompe_verrouillee = False
        self._mode_sirene = "off"

        if simulation:
            self.sirene = SortieFactice("SIRÈNE")
            self.pompe = SortieFactice("POMPE")
            self.bouton = None
        else:
            from gpiozero import Button, DigitalOutputDevice
            # La plupart des modules relais s'activent avec un niveau BAS
            self.sirene = DigitalOutputDevice(PIN_SIRENE, active_high=not active_low,
                                              initial_value=False)
            self.pompe = DigitalOutputDevice(PIN_POMPE, active_high=not active_low,
                                             initial_value=False)
            self.bouton = Button(PIN_BOUTON, pull_up=True, bounce_time=0.1)

    # --- Bouton d'arrêt manuel ------------------------------------------------
    def arret_manuel(self, maintenant):
        print("  >>> ARRÊT MANUEL : tout est coupé pendant 5 min")
        self.arret_jusqua = maintenant + DUREE_ARRET

    def verifier_bouton(self, maintenant):
        if self.bouton is not None and self.bouton.is_pressed:
            self.arret_manuel(maintenant)

    # --- Application du niveau ------------------------------------------------
    def _sirene(self, mode):
        if mode == self._mode_sirene:
            return
        self._mode_sirene = mode
        {"off": self.sirene.off, "on": self.sirene.on,
         "bips": self.sirene.blink}[mode]()

    def _arreter_pompe(self):
        if self.pompe_depuis is not None:
            self.pompe.off()
            self.pompe_depuis = None

    def appliquer(self, niveau: Niveau, maintenant: float):
        if maintenant < self.arret_jusqua:
            self._sirene("off")
            self._arreter_pompe()
            return

        # Sirène
        if niveau >= Niveau.FEU:
            self._sirene("on")
        elif niveau == Niveau.ALERTE:
            self._sirene("bips")
        else:
            self._sirene("off")

        # Pompe
        if niveau < Niveau.FEU:
            self.pompe_verrouillee = False      # danger passé : on réarme

        if self.pompe_depuis is not None:
            duree = maintenant - self.pompe_depuis
            if duree >= POMPE_MAX:
                print("  >>> Pompe arrêtée : durée max atteinte (vérifier le réservoir)")
                self._arreter_pompe()
                self.pompe_verrouillee = True
            elif niveau < Niveau.FEU_CONFIRME and duree >= POMPE_MIN:
                self._arreter_pompe()
        elif niveau == Niveau.FEU_CONFIRME and not self.pompe_verrouillee:
            self.pompe.on()
            self.pompe_depuis = maintenant

    def tout_couper(self):
        self._sirene("off")
        self._arreter_pompe()

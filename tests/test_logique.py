"""Tests de la logique de décision. Lancer avec : python3 -m unittest -v"""

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "passerelle"))

from actionneurs import POMPE_MAX, POMPE_MIN, Actionneurs  # noqa: E402
from logique import DELAI_MUET, Detecteur, Mesure, Niveau  # noqa: E402


def mesure(t=22, h=45, f=0, s=300, id="zone1"):
    return Mesure(id=id, t=t, h=h, f=f, s=s)


class TestDetecteur(unittest.TestCase):
    def setUp(self):
        self.d = Detecteur()

    def test_air_normal(self):
        niveau, _ = self.d.evaluer(mesure(), 0)
        self.assertEqual(niveau, Niveau.NORMAL)

    def test_flamme_seule_ne_declenche_pas_le_feu(self):
        # Un rayon de soleil sur le capteur IR ne doit pas lancer la pompe
        niveau, _ = self.d.evaluer(mesure(f=1), 0)
        self.assertEqual(niveau, Niveau.ALERTE)

    def test_air_sec_donne_alerte(self):
        niveau, _ = self.d.evaluer(mesure(h=15), 0)
        self.assertEqual(niveau, Niveau.ALERTE)

    def test_deux_indices_donnent_feu(self):
        niveau, indices = self.d.evaluer(mesure(t=60, f=1), 0)
        self.assertEqual(niveau, Niveau.FEU)
        self.assertEqual(len(indices), 2)

    def test_feu_confirme_au_deuxieme_message(self):
        self.d.evaluer(mesure(t=60, f=1), 0)
        niveau, _ = self.d.evaluer(mesure(t=61, f=1), 5)
        self.assertEqual(niveau, Niveau.FEU_CONFIRME)

    def test_confirmation_remise_a_zero(self):
        self.d.evaluer(mesure(t=60, f=1), 0)
        self.d.evaluer(mesure(), 5)
        niveau, _ = self.d.evaluer(mesure(t=60, f=1), 10)
        self.assertEqual(niveau, Niveau.FEU)

    def test_hausse_rapide_compte_comme_indice(self):
        # 25 -> 32,5 °C en 30 s = 15 °C/min, plus de la fumée
        self.d.evaluer(mesure(t=25), 0)
        self.d.evaluer(mesure(t=28.75), 15)
        niveau, indices = self.d.evaluer(mesure(t=32.5, s=2500), 30)
        self.assertEqual(niveau, Niveau.FEU)
        self.assertTrue(any("hausse" in i for i in indices))

    def test_refroidissement_nest_pas_une_hausse(self):
        for i, t in enumerate([60, 55, 50, 45, 40]):
            niveau, indices = self.d.evaluer(mesure(t=t), i * 5)
        self.assertFalse(any("hausse" in i for i in indices))

    def test_noeud_muet(self):
        self.d.evaluer(mesure(), 0)
        muets = self.d.verifier_silence(DELAI_MUET + 1)
        self.assertEqual(muets, ["zone1"])
        self.assertEqual(self.d.niveau_global(), Niveau.ALERTE)

    def test_niveau_global_prend_le_pire_noeud(self):
        self.d.evaluer(mesure(id="zone1"), 0)
        self.d.evaluer(mesure(id="zone2", t=60, f=1), 0)
        self.assertEqual(self.d.niveau_global(), Niveau.FEU)


class TestActionneurs(unittest.TestCase):
    def setUp(self):
        self.a = Actionneurs(simulation=True)

    def test_pompe_seulement_si_feu_confirme(self):
        self.a.appliquer(Niveau.FEU, 0)
        self.assertEqual(self.a.pompe.etat, "off")
        self.assertEqual(self.a.sirene.etat, "on")
        self.a.appliquer(Niveau.FEU_CONFIRME, 1)
        self.assertEqual(self.a.pompe.etat, "on")

    def test_pompe_tourne_au_moins_pompe_min(self):
        self.a.appliquer(Niveau.FEU_CONFIRME, 0)
        self.a.appliquer(Niveau.NORMAL, POMPE_MIN - 1)
        self.assertEqual(self.a.pompe.etat, "on")
        self.a.appliquer(Niveau.NORMAL, POMPE_MIN + 1)
        self.assertEqual(self.a.pompe.etat, "off")

    def test_pompe_coupee_apres_pompe_max(self):
        self.a.appliquer(Niveau.FEU_CONFIRME, 0)
        self.a.appliquer(Niveau.FEU_CONFIRME, POMPE_MAX + 1)
        self.assertEqual(self.a.pompe.etat, "off")
        # Verrouillée tant que le danger n'est pas retombé
        self.a.appliquer(Niveau.FEU_CONFIRME, POMPE_MAX + 2)
        self.assertEqual(self.a.pompe.etat, "off")

    def test_arret_manuel_coupe_tout(self):
        self.a.appliquer(Niveau.FEU_CONFIRME, 0)
        self.a.arret_manuel(1)
        self.a.appliquer(Niveau.FEU_CONFIRME, 2)
        self.assertEqual(self.a.pompe.etat, "off")
        self.assertEqual(self.a.sirene.etat, "off")

    def test_alerte_fait_des_bips(self):
        self.a.appliquer(Niveau.ALERTE, 0)
        self.assertEqual(self.a.sirene.etat, "bips")


if __name__ == "__main__":
    unittest.main()

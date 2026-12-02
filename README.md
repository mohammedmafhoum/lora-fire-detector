# 🔥 Détecteur de feu LoRa + Raspberry Pi

Système IoT qui détecte un début d'incendie à distance (jusqu'à 1-2 km) et réagit tout seul : **sirène**, puis **pompe d'extinction** si le feu est confirmé.

Des nœuds capteurs sur batterie (ESP32 + LoRa) mesurent la température, l'humidité, la flamme et la fumée, puis envoient leurs mesures par radio LoRa à un Raspberry Pi qui décide quoi faire.

```
 [NŒUD CAPTEUR]  ~~~ LoRa 915 MHz (1-2 km) ~~~>  [RÉCEPTEUR]  --USB-->  [RASPBERRY PI]
  ESP32 + RFM95W                                   ESP32 + RFM95W          passerelle.py
  DHT22 (temp/humidité)                                                     ├─ Relais 1 → sirène
  Capteur de flamme IR                                                      ├─ Relais 2 → pompe
  MQ-2 (fumée)                                                              └─ Bouton d'arrêt
```

## Pourquoi LoRa ?

| | Wi-Fi | Cellulaire (4G) | **LoRa** |
|---|---|---|---|
| Portée | ~50 m | partout où il y a du réseau | **1-2 km en ville, 5-10 km en campagne** |
| Consommation | élevée | élevée | **très faible (des mois sur batterie)** |
| Coût par nœud | faible | carte SIM + forfait | **faible, sans abonnement** |
| Infrastructure | routeur nécessaire | opérateur | **aucune (réseau privé)** |

Un feu de forêt, de grange ou d'entrepôt démarre souvent **loin de tout réseau Wi-Fi**. LoRa envoie de petits messages très loin avec très peu d'énergie : c'est exactement ce qu'il faut pour des capteurs isolés.

## Démo sans matériel (30 secondes)

Il suffit de Python 3, aucune bibliothèque :

```bash
cd passerelle
python3 simulateur.py | python3 passerelle.py --sim
```

Le simulateur joue un scénario complet : air normal → la chaleur monte → feu (flamme + fumée) → la pompe s'allume → refroidissement → retour au calme.

```
NORMAL        zone1 #7    T= 21.9°C H=45.4% flamme=0 fumée=300   RSSI=-102 dBm
ALERTE        zone1 #9    T= 27.8°C H=40.0% flamme=0 fumée=460   RSSI=-101 dBm  hausse 13°C/min
    [SIRÈNE] off -> bips
FEU           zone1 #19   T= 58.2°C H=15.0% flamme=0 fumée=1260  RSSI=-95 dBm   temp 58°C, hausse 79°C/min, sec 15%
    [SIRÈNE] bips -> on
FEU_CONFIRME  zone1 #20   T= 59.8°C H=11.9% flamme=1 fumée=1660  RSSI=-93 dBm   flamme, temp 60°C, hausse 84°C/min, sec 12%
    [POMPE] off -> on
...
ALERTE        zone1 #37   T= 54.7°C H=31.3% flamme=0 fumée=2200  RSSI=-93 dBm   fumée, chaud 55°C
    [SIRÈNE] on -> bips
    [POMPE] on -> off
NORMAL        zone1 #42   T= 42.6°C H=40.5% flamme=0 fumée=1200  RSSI=-102 dBm
    [SIRÈNE] bips -> off
```

Toutes les mesures sont enregistrées dans `mesures.csv`.

## Logique de décision

| Niveau | Condition | Action |
|---|---|---|
| `NORMAL` | rien d'anormal | tout éteint |
| `ALERTE` | 1 seul indice, T ≥ 45 °C, humidité ≤ 20 %, ou nœud muet > 60 s | sirène en bips |
| `FEU` | **2 indices ou plus** parmi : flamme, T ≥ 57 °C, hausse ≥ 8 °C/min, fumée | sirène continue |
| `FEU_CONFIRME` | `FEU` sur 2 messages de suite | pompe ON (min 30 s, max 5 min) |

**Pourquoi exiger 2 indices ?** Un capteur de flamme IR peut réagir au soleil, et un DHT22 seul est lent. Combiner les indices évite d'arroser pour rien.

**Sécurités :**
- la pompe tourne au moins 30 s une fois lancée, et jamais plus de 5 min d'affilée (réservoir vide, capteur bloqué…)
- le bouton d'arrêt manuel coupe tout pendant 5 min
- si un nœud ne répond plus pendant 60 s, la passerelle passe en alerte : un capteur détruit par le feu est aussi un signal
- la hausse de température est calculée par régression linéaire sur 30 s, ce qui lisse le bruit du capteur

## Structure du projet

```
├── firmware/
│   ├── noeud_capteur/noeud_capteur.ino    # ESP32 + capteurs → envoi LoRa
│   └── recepteur_lora/recepteur_lora.ino  # ESP32 → réception LoRa → USB vers le Pi
├── passerelle/
│   ├── passerelle.py      # programme principal sur le Raspberry Pi
│   ├── logique.py         # décision (sans matériel, testable)
│   ├── actionneurs.py     # sirène, pompe, bouton (gpiozero)
│   ├── simulateur.py      # faux nœud pour la démo
│   └── requirements.txt
├── tests/test_logique.py  # 15 tests unitaires
└── docs/cablage.md        # matériel et câblage détaillé
```

## Installation sur le vrai matériel

1. **Arduino IDE** : ajoute la carte « esp32 » (Espressif) et les bibliothèques *LoRa* (Sandeep Mistry) et *DHT sensor library* (Adafruit).
2. Change `NODE_ID` dans `noeud_capteur.ino` si tu as plusieurs zones, puis téléverse-le sur l'ESP32 capteur. Téléverse `recepteur_lora.ino` sur l'autre ESP32.
3. Branche le récepteur en USB au Raspberry Pi, puis :
   ```bash
   cd passerelle
   pip install -r requirements.txt
   python3 passerelle.py --port /dev/ttyUSB0     # ou /dev/ttyACM0
   ```

Le matériel complet et le câblage sont dans [`docs/cablage.md`](docs/cablage.md).

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Pistes d'amélioration

- [ ] Plusieurs nœuds (`zone2`, `zone3`…) avec une vanne par zone
- [ ] Notifications Telegram ou courriel
- [ ] Tableau de bord web (Flask ou Grafana) avec l'historique de `mesures.csv`
- [ ] Nœud sur batterie avec *deep sleep* de l'ESP32 et panneau solaire
- [ ] Passage à LoRaWAN (The Things Network) pour un déploiement à grande échelle
- [ ] Extinction par ondes sonores basse fréquence (30-60 Hz), une piste de recherche pour les petits feux

## Technologies

`C++ / Arduino` · `ESP32` · `LoRa (SX1276, 915 MHz)` · `Python 3` · `Raspberry Pi` · `gpiozero` · `pyserial` · `unittest`

---

> ⚠️ **Projet éducatif.** Ce système ne remplace pas un détecteur de fumée ou des gicleurs certifiés.

Auteur : **Mohammed Mafhoum** · [LinkedIn](https://www.linkedin.com/in/mohammed-mafhoum-81936520b) · [GitHub](https://github.com/mohammedmafhoum)

# Matériel et câblage

## Liste du matériel

| Qté | Pièce | Rôle |
|---|---|---|
| 2 | ESP32 DevKit | microcontrôleur (nœud + récepteur) |
| 2 | RFM95W / SX1276 **915 MHz** + antenne | radio LoRa (915 MHz = bande légale au Canada) |
| 1 | DHT22 (ou BME280, plus précis) | température + humidité |
| 1 | Capteur de flamme IR (module 3-4 broches) | détection de flamme |
| 1 | MQ-2 | fumée / gaz |
| 1 | Raspberry Pi (3, 4 ou 5) | décision |
| 1 | Module 2 relais 5 V (optocouplé) | commande sirène + pompe |
| 1 | Sirène ou buzzer 12 V | alarme |
| 1 | Petite pompe 12 V + réservoir (ou électrovanne 12 V) | extinction |
| 1 | Alimentation 12 V séparée | pour la sirène et la pompe |
| 1 | Bouton poussoir | arrêt manuel |

## ESP32 → RFM95W (même câblage sur les 2 ESP32)

| RFM95W | ESP32 |
|---|---|
| SCK | GPIO 18 |
| MISO | GPIO 19 |
| MOSI | GPIO 23 |
| NSS | GPIO 5 |
| RST | GPIO 14 |
| DIO0 | GPIO 26 |
| 3.3V | 3.3V |
| GND | GND |

> ⚠️ Le RFM95W fonctionne en **3,3 V seulement**. Ne jamais l'alimenter sans antenne : ça peut griller l'étage d'émission.

## Capteurs sur le nœud

| Capteur | Broche | Remarque |
|---|---|---|
| DHT22 DATA | GPIO 4 | résistance 10 kΩ vers 3,3 V si ce n'est pas un module |
| Flamme DO | GPIO 27 | sortie active à l'état BAS |
| MQ-2 AO | GPIO 34 | **diviseur de tension obligatoire** (10 kΩ / 20 kΩ) : le MQ-2 sort jusqu'à 5 V |

## Raspberry Pi

| Pi (BCM) | Vers |
|---|---|
| GPIO 17 | IN1 du relais (sirène) |
| GPIO 27 | IN2 du relais (pompe) |
| GPIO 22 | bouton → GND |
| 5V / GND | VCC / GND du module relais |

Les contacts des relais (COM / NO) coupent le **+12 V** de la sirène et de la pompe. Le 12 V ne touche jamais le Pi.

## Calibration

- **MQ-2** : laisse-le chauffer 24-48 h la première fois, note la valeur en air propre, puis règle `SEUIL_FUMEE` dans `passerelle/logique.py` à environ 2× cette valeur.
- **Capteur de flamme** : ajuste le potentiomètre pour qu'il réagisse à un briquet à ~50 cm, mais pas à la lumière de la pièce.
- **Chaleur** : teste avec un séchoir à cheveux sur le DHT22. Pas de vraie flamme près des circuits.

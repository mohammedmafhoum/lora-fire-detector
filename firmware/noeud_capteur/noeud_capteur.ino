/*
 * Nœud capteur LoRa - Détecteur de feu
 * ESP32 + RFM95W (915 MHz) + DHT22 + capteur de flamme IR + MQ-2
 *
 * Envoie un petit message JSON toutes les 10 s en temps normal,
 * et toutes les 2 s dès qu'une mesure semble anormale.
 *
 * Bibliothèques : "LoRa" (Sandeep Mistry), "DHT sensor library" (Adafruit)
 */

#include <SPI.h>
#include <LoRa.h>
#include <DHT.h>

// ---- Identité du nœud (changer pour chaque zone) ----
#define NODE_ID "zone1"

// ---- Broches LoRa (RFM95W) ----
#define LORA_SCK   18
#define LORA_MISO  19
#define LORA_MOSI  23
#define LORA_NSS    5
#define LORA_RST   14
#define LORA_DIO0  26

// ---- Paramètres radio (identiques sur le récepteur) ----
#define LORA_FREQ       915E6   // bande ISM légale au Canada / É.-U.
#define LORA_SF         9       // spreading factor : plus haut = plus loin, plus lent
#define LORA_BW         125E3
#define LORA_SYNC_WORD  0xF3    // réseau privé : ignore les autres appareils LoRa
#define LORA_TX_POWER   17      // dBm

// ---- Capteurs ----
#define PIN_DHT     4
#define PIN_FLAMME  27   // sortie DO du module, active à l'état BAS
#define PIN_FUMEE   34   // sortie AO du MQ-2 (via diviseur de tension !)
#define DHT_TYPE    DHT22

// ---- Intervalles d'envoi ----
const unsigned long INTERVALLE_NORMAL = 10000;  // ms
const unsigned long INTERVALLE_URGENT = 2000;   // ms

// Seuils "locaux" pour accélérer l'envoi (la vraie décision se fait sur le Pi)
const float TEMP_SUSPECTE = 40.0;
const int   FUMEE_SUSPECTE = 1500;

DHT dht(PIN_DHT, DHT_TYPE);
unsigned long seq = 0;
unsigned long dernierEnvoi = 0;
float derniereTemp = NAN, derniereHum = NAN;

void setup() {
  Serial.begin(115200);
  delay(500);
  Serial.println("Noeud capteur " NODE_ID);

  pinMode(PIN_FLAMME, INPUT);
  analogReadResolution(12);   // 0-4095
  dht.begin();

  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_NSS);
  LoRa.setPins(LORA_NSS, LORA_RST, LORA_DIO0);
  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println("ERREUR : module LoRa introuvable, verifier le cablage");
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW);
  LoRa.setSyncWord(LORA_SYNC_WORD);
  LoRa.setTxPower(LORA_TX_POWER);
  LoRa.enableCrc();
  Serial.println("LoRa OK");
}

void loop() {
  // Lecture des capteurs
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    // Le DHT22 rate parfois une lecture : on garde la dernière valeur valide
    t = derniereTemp;
    h = derniereHum;
  } else {
    derniereTemp = t;
    derniereHum = h;
  }
  int flamme = (digitalRead(PIN_FLAMME) == LOW) ? 1 : 0;
  int fumee = analogRead(PIN_FUMEE);

  bool suspect = flamme || fumee >= FUMEE_SUSPECTE || (!isnan(t) && t >= TEMP_SUSPECTE);
  unsigned long intervalle = suspect ? INTERVALLE_URGENT : INTERVALLE_NORMAL;

  if (millis() - dernierEnvoi >= intervalle && !isnan(t)) {
    dernierEnvoi = millis();

    // Message court : moins d'octets = moins de temps d'antenne = moins d'énergie
    char msg[96];
    snprintf(msg, sizeof(msg),
             "{\"id\":\"%s\",\"n\":%lu,\"t\":%.1f,\"h\":%.1f,\"f\":%d,\"s\":%d}",
             NODE_ID, seq++, t, h, flamme, fumee);

    LoRa.beginPacket();
    LoRa.print(msg);
    LoRa.endPacket();

    Serial.print("Envoye : ");
    Serial.println(msg);
  }

  delay(200);
}

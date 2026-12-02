/*
 * Récepteur LoRa - Détecteur de feu
 * ESP32 + RFM95W (915 MHz), branché en USB au Raspberry Pi.
 *
 * Reçoit les paquets des nœuds et les renvoie au Pi sur le port série,
 * une ligne JSON par paquet :
 *   {"data":{...message du noeud...},"rssi":-92,"snr":7.5}
 *
 * Bibliothèque : "LoRa" (Sandeep Mistry)
 */

#include <SPI.h>
#include <LoRa.h>

#define LORA_SCK   18
#define LORA_MISO  19
#define LORA_MOSI  23
#define LORA_NSS    5
#define LORA_RST   14
#define LORA_DIO0  26

// Doivent être identiques à ceux du nœud capteur
#define LORA_FREQ       915E6
#define LORA_SF         9
#define LORA_BW         125E3
#define LORA_SYNC_WORD  0xF3

void setup() {
  Serial.begin(115200);
  delay(500);

  SPI.begin(LORA_SCK, LORA_MISO, LORA_MOSI, LORA_NSS);
  LoRa.setPins(LORA_NSS, LORA_RST, LORA_DIO0);
  if (!LoRa.begin(LORA_FREQ)) {
    Serial.println("ERREUR : module LoRa introuvable");
    while (true) delay(1000);
  }
  LoRa.setSpreadingFactor(LORA_SF);
  LoRa.setSignalBandwidth(LORA_BW);
  LoRa.setSyncWord(LORA_SYNC_WORD);
  LoRa.enableCrc();
  Serial.println("Recepteur LoRa pret");
}

void loop() {
  int taille = LoRa.parsePacket();
  if (taille == 0) return;

  String contenu = "";
  while (LoRa.available()) {
    contenu += (char)LoRa.read();
  }

  // On ne transmet que ce qui ressemble à un message JSON complet
  contenu.trim();
  if (!contenu.startsWith("{") || !contenu.endsWith("}")) {
    Serial.print("Paquet ignore : ");
    Serial.println(contenu);
    return;
  }

  Serial.print("{\"data\":");
  Serial.print(contenu);
  Serial.print(",\"rssi\":");
  Serial.print(LoRa.packetRssi());
  Serial.print(",\"snr\":");
  Serial.print(LoRa.packetSnr(), 1);
  Serial.println("}");
}

// =============================================================================
// CARONTE V1 — ESTACIÓN DE TIERRA
// ESP32 DevKit — Bridge transparente LoRa (E32-900T20D) ↔ USB Serial
// =============================================================================
// El ESP32 reenvía bytes entre el E32 y el PC sin modificarlos.
// Todo el protocolo y la lógica viven en el software del PC (Python/PyQt6).
//
// CONEXIONES:
//   E32 TXD → ESP32 GPIO16 (RX2)
//   E32 RXD → ESP32 GPIO17 (TX2)
//   E32 M0  → ESP32 GPIO18
//   E32 M1  → ESP32 GPIO19
//   E32 AUX → ESP32 GPIO21
//   E32 VCC → 3.3V
//   E32 GND → GND
//
// BAUD PC→ESP32: 115200 (USB)
// BAUD ESP32→E32: 9600 (E32 de fábrica)
// =============================================================================

#define PIN_E32_RX    16
#define PIN_E32_TX    17
#define PIN_E32_M0    18
#define PIN_E32_M1    19
#define PIN_E32_AUX   21

#define E32_BAUD      9600
#define USB_BAUD      115200
#define AUX_TIMEOUT   200   // ms para esperar AUX HIGH antes de TX al E32

HardwareSerial E32Serial(2);  // UART2

void setup() {
    Serial.begin(USB_BAUD);      // USB → PC
    E32Serial.begin(E32_BAUD, SERIAL_8N1, PIN_E32_RX, PIN_E32_TX);

    pinMode(PIN_E32_M0,  OUTPUT);
    pinMode(PIN_E32_M1,  OUTPUT);
    pinMode(PIN_E32_AUX, INPUT);

    // Modo normal: M0=0, M1=0 — transmisión transparente
    digitalWrite(PIN_E32_M0, LOW);
    digitalWrite(PIN_E32_M1, LOW);

    // Esperar a que el E32 esté listo
    uint32_t start = millis();
    while (!digitalRead(PIN_E32_AUX) && (millis() - start) < 3000) delay(10);

    // Notificar al PC que el bridge está listo
    // El PC espera esta cadena para confirmar la conexión
    Serial.println("CARONTE_GS_READY");
}

void loop() {
    // E32 → PC: reenviar telemetría de Caronte
    while (E32Serial.available()) {
        Serial.write(E32Serial.read());
    }

    // PC → E32: reenviar comandos uplink
    // Solo enviar cuando AUX está HIGH (E32 listo)
    if (Serial.available()) {
        // Verificar AUX antes de transmitir
        uint32_t start = millis();
        while (!digitalRead(PIN_E32_AUX) && (millis() - start) < AUX_TIMEOUT);

        while (Serial.available()) {
            E32Serial.write(Serial.read());
        }
    }
}

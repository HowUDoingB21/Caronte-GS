// =============================================================================
// FAKE TELEMETRY — Caronte V1
// Generador de telemetría sintética para prueba de la estación terrena
// Hardware: ESP32 WROOM DevKit — conectado por USB a la PC
// =============================================================================
//
// PROTOCOLO: Idéntico al firmware real (LoRaTelemetry.h)
//   [0xCA][TYPE][SEQ][PAYLOAD...]
//
// PERFIL DE VUELO SIMULADO:
//   PAD (5s) → POWERED_1 (4s) → STAGING (1s) → POWERED_2 (3s)
//   → COASTING (8s) → APOGEE (instantáneo) → DESCENT (20s) → LANDED
//
// FUNCIONALIDADES:
//   - Simulación física continua (altitud, velocidad, actitud)
//   - Ruido gaussiano en todos los sensores
//   - Oscilación de actitud con corrección PID simulada
//   - GPS con posición que se desplaza durante el vuelo
//   - EKF healthy / ZUPT activo en PAD
//   - Eventos pirotécnicos en staging y apogeo
//   - Serial Monitor muestra estado cada 1s (115200 baud)
//
// USO:
//   1. Flashear en ESP32 WROOM DevKit
//   2. Conectar USB a la PC
//   3. En la estación terrena, seleccionar el puerto COM del ESP32
//   4. Clic en "Conectar" — la GS recibirá el vuelo completo automáticamente
//   5. Para reiniciar la simulación: presionar el botón EN (reset) del ESP32
//
// NOTAS:
//   - El ESP32 también escucha comandos uplink de la GS (ARM, DISARM, etc.)
//     y los refleja en el Serial Monitor para verificar que se envían bien.
//   - BAUD: 115200 (igual que el bridge real)
// =============================================================================

#include <Arduino.h>
#include <math.h>

// ---------------------------------------------------------------------------
// PROTOCOLO — sincronizado con LoRaTelemetry.h
// ---------------------------------------------------------------------------

#define SYNC_BYTE        0xCA

#define PKT_STATUS       0x01
#define PKT_ATTITUDE     0x02
#define PKT_POSITION     0x03
#define PKT_PYRO_EVENT   0x04
#define PKT_HEARTBEAT    0x05

// Comandos uplink (tierra → FC) — solo para parsear y loguear
#define CMD_ARM          0xA1
#define CMD_DISARM       0xA2
#define CMD_FORCE_PHASE  0xA3
#define CMD_SET_GAINS    0xA4
#define CMD_RUNCAM_START 0xC0
#define CMD_RUNCAM_STOP  0xC1
#define CMD_CAL_START    0xD0
#define CMD_ENTER_TEST   0xB0

// Fases
#define PHASE_PAD       0
#define PHASE_POWERED_1 1
#define PHASE_STAGING   2
#define PHASE_POWERED_2 3
#define PHASE_COASTING  4
#define PHASE_APOGEE    5
#define PHASE_DESCENT   6
#define PHASE_LANDED    7

const char* PHASE_NAMES[] = {
    "PAD", "POWERED_1", "STAGING", "POWERED_2",
    "COASTING", "APOGEE", "DESCENT", "LANDED"
};

// ---------------------------------------------------------------------------
// STRUCTS DE PAQUETES — pragma pack para que no haya padding
// ---------------------------------------------------------------------------

#pragma pack(push, 1)

struct PktStatus {
    uint8_t  flight_phase;
    uint8_t  flags;
    uint16_t flight_time_s;
    float    max_altitude;
    int8_t   rssi;
    uint8_t  seq_rx;
    uint8_t  flags2;
    uint8_t  _pad;
};

struct PktAttitude {
    int16_t roll_cdeg;
    int16_t pitch_cdeg;
    int16_t yaw_cdeg;
    int16_t roll_rate_mrd;
    int16_t pitch_rate_mrd;
    int16_t yaw_rate_mrd;
    int16_t delta1_cdeg;
    int16_t delta2_cdeg;
    int16_t delta3_cdeg;
    int16_t speed_cms;
    uint8_t ekf_var_alt_dm2;
    uint8_t ekf_var_att_mrad;
};

struct PktPosition {
    float   altitude_agl;
    float   vertical_speed;
    float   air_density;
    int32_t lat_1e7;
    int32_t lon_1e7;
    int16_t gps_alt_m;
    uint8_t gps_sats;
    uint8_t sigma_vH_dm;
    uint8_t gps_updates;
    uint8_t _pad[3];
};

struct PktPyroEvent {
    uint8_t  channel;
    uint8_t  event_type;
    uint16_t flight_time_s;
};

#pragma pack(pop)

// ---------------------------------------------------------------------------
// ESTADO DE LA SIMULACIÓN
// ---------------------------------------------------------------------------

struct SimState {
    // Fase
    uint8_t  phase      = PHASE_PAD;
    uint32_t phase_start_ms = 0;
    uint32_t launch_ms  = 0;

    // Cinemática vertical
    float    alt_agl    = 0.0f;     // [m]
    float    vz         = 0.0f;     // [m/s] positivo = subiendo
    float    az_thrust  = 0.0f;     // [m/s²] aceleración neta

    // Actitud — oscilación simulada + corrección PID
    float    roll       = 0.0f;     // [rad]
    float    pitch      = 0.02f;    // [rad] perturbación inicial pequeña
    float    yaw        = 0.0f;     // [rad]
    float    roll_rate  = 0.0f;
    float    pitch_rate = 0.0f;
    float    yaw_rate   = 0.0f;

    // Aletas
    float    delta1     = 0.0f;
    float    delta2     = 0.0f;
    float    delta3     = 0.0f;

    // GPS — coordenadas base en México (ajustar al sitio de lanzamiento)
    double   lat        = 20.6597;  // Guadalajara como placeholder
    double   lon        = -103.3496;
    float    gps_alt_msl = 1566.0f; // Altitud MSL del sitio [m]
    uint8_t  gps_sats   = 8;
    float    hdop       = 1.2f;
    uint8_t  gps_updates = 0;

    // Otros
    float    air_density = 1.225f;
    float    max_alt    = 0.0f;
    float    speed      = 0.0f;
    bool     armed      = false;
    bool     pyro4_sent = false;
    bool     pyro1_sent = false;
    bool     landed_sent = false;
};

SimState sim;

// Contadores de secuencia de TX
uint8_t seq_tx = 0;

// Timers de envío (ms)
uint32_t last_status_ms   = 0;
uint32_t last_attitude_ms = 0;
uint32_t last_position_ms = 0;
uint32_t last_hb_ms       = 0;
uint32_t last_debug_ms    = 0;
uint32_t last_phys_ms     = 0;

// Parser de uplink (máquina de estados)
enum RxState { RX_SYNC, RX_TYPE, RX_SEQ, RX_PAYLOAD };
RxState  rx_state      = RX_SYNC;
uint8_t  rx_type       = 0;
uint8_t  rx_buf[32];
uint8_t  rx_len        = 0;
uint8_t  rx_expected   = 0;

// Tabla de tamaños de payload para comandos uplink esperados
uint8_t uplinkPayloadSize(uint8_t type) {
    switch (type) {
        case CMD_ARM:          return 0;
        case CMD_DISARM:       return 0;
        case CMD_FORCE_PHASE:  return 1;
        case CMD_SET_GAINS:    return 4;
        case CMD_RUNCAM_START: return 0;
        case CMD_RUNCAM_STOP:  return 0;
        case CMD_CAL_START:    return 0;
        case CMD_ENTER_TEST:   return 0;
        default:               return 0xFF; // desconocido
    }
}

// ---------------------------------------------------------------------------
// UTILIDADES — ruido, física, envío
// ---------------------------------------------------------------------------

// Ruido gaussiano aproximado (suma de 4 uniformes → distribución de Bell)
float randNormal(float sigma) {
    float r = 0;
    for (int i = 0; i < 4; i++) r += (float)random(-1000, 1001) / 1000.0f;
    return r * sigma * 0.5f;
}

// Enviar un paquete: [SYNC][TYPE][SEQ][PAYLOAD]
void sendPacket(uint8_t type, const uint8_t* payload, uint8_t len) {
    Serial.write(SYNC_BYTE);
    Serial.write(type);
    Serial.write(seq_tx++);
    if (len > 0) Serial.write(payload, len);
}

// Wrap angular a [-π, π]
float wrapAngle(float a) {
    while (a >  M_PI) a -= 2.0f * M_PI;
    while (a < -M_PI) a += 2.0f * M_PI;
    return a;
}

// ---------------------------------------------------------------------------
// LÓGICA DE FASES
// ---------------------------------------------------------------------------

// Duración de cada fase [ms] — ajustar para pruebas más rápidas/lentas
#define DUR_PAD_MS       6000
#define DUR_POWERED1_MS  4000
#define DUR_STAGING_MS   1200
#define DUR_POWERED2_MS  3500
#define DUR_COASTING_MS  9000
#define DUR_APOGEE_MS    200
#define DUR_DESCENT_MS   22000

// Empuje simulado por fase [m/s²]
#define THRUST_MOTOR1    80.0f   // ~8g — motor 1
#define THRUST_MOTOR2    70.0f   // ~7g — motor 2
#define DRAG_COEFF       0.004f  // drag ∝ v²
#define GRAVITY          9.80665f

void updatePhase() {
    uint32_t now = millis();
    uint32_t dt_phase = now - sim.phase_start_ms;

    switch (sim.phase) {

    case PHASE_PAD:
        // EKF ZUPT activo en PAD — actitud oscila levemente por viento
        sim.pitch += randNormal(0.0005f);
        sim.roll  += randNormal(0.0003f);
        sim.az_thrust = 0.0f;
        sim.vz    = 0.0f;

        if (dt_phase >= DUR_PAD_MS) {
            sim.phase       = PHASE_POWERED_1;
            sim.phase_start_ms = now;
            sim.launch_ms   = now;
            Serial.println("[SIM] → PHASE_POWERED_1 (despegue)");
        }
        break;

    case PHASE_POWERED_1:
        sim.az_thrust = THRUST_MOTOR1;
        if (dt_phase >= DUR_POWERED1_MS) {
            sim.phase       = PHASE_STAGING;
            sim.phase_start_ms = now;
            sim.az_thrust   = 0.0f;
            Serial.println("[SIM] → PHASE_STAGING (burnout motor 1)");
        }
        break;

    case PHASE_STAGING:
        sim.az_thrust = 0.0f;
        // Enviar evento pirotécnico Pyro4 una sola vez
        if (!sim.pyro4_sent) {
            PktPyroEvent ev;
            ev.channel       = 4;
            ev.event_type    = 1;
            ev.flight_time_s = (uint16_t)((now - sim.launch_ms) / 1000);
            sendPacket(PKT_PYRO_EVENT, (uint8_t*)&ev, sizeof(ev));
            sim.pyro4_sent = true;
            Serial.println("[SIM] Pyro4 disparado (evento enviado)");
        }
        if (dt_phase >= DUR_STAGING_MS) {
            sim.phase       = PHASE_POWERED_2;
            sim.phase_start_ms = now;
            Serial.println("[SIM] → PHASE_POWERED_2 (separacion confirmada)");
        }
        break;

    case PHASE_POWERED_2:
        sim.az_thrust = THRUST_MOTOR2;
        if (dt_phase >= DUR_POWERED2_MS) {
            sim.phase       = PHASE_COASTING;
            sim.phase_start_ms = now;
            sim.az_thrust   = 0.0f;
            Serial.println("[SIM] → PHASE_COASTING (burnout motor 2)");
        }
        break;

    case PHASE_COASTING:
        sim.az_thrust = 0.0f;
        if (sim.vz <= 0.0f || dt_phase >= DUR_COASTING_MS) {
            sim.phase       = PHASE_APOGEE;
            sim.phase_start_ms = now;
            sim.max_alt     = sim.alt_agl;
            Serial.print("[SIM] → PHASE_APOGEE — Alt max: ");
            Serial.print(sim.alt_agl, 1); Serial.println(" m");
        }
        break;

    case PHASE_APOGEE:
        // Enviar Pyro1 (recuperación)
        if (!sim.pyro1_sent) {
            PktPyroEvent ev;
            ev.channel       = 1;
            ev.event_type    = 1;
            ev.flight_time_s = (uint16_t)((now - sim.launch_ms) / 1000);
            sendPacket(PKT_PYRO_EVENT, (uint8_t*)&ev, sizeof(ev));
            sim.pyro1_sent = true;
            Serial.println("[SIM] Pyro1 disparado — recuperación");
        }
        if (dt_phase >= DUR_APOGEE_MS) {
            sim.phase       = PHASE_DESCENT;
            sim.phase_start_ms = now;
            Serial.println("[SIM] → PHASE_DESCENT");
        }
        break;

    case PHASE_DESCENT:
        // Paracaídas: velocidad de descenso limitada a ~8 m/s
        if (sim.vz < -8.0f) sim.vz = -8.0f + randNormal(0.2f);
        if (sim.alt_agl <= 0.2f || dt_phase >= DUR_DESCENT_MS) {
            sim.alt_agl = 0.0f;
            sim.vz      = 0.0f;
            sim.phase   = PHASE_LANDED;
            sim.phase_start_ms = now;
            Serial.println("[SIM] → PHASE_LANDED");
        }
        break;

    case PHASE_LANDED:
        sim.vz        = 0.0f;
        sim.az_thrust = 0.0f;
        // Una sola notificación por Serial
        if (!sim.landed_sent) {
            Serial.print("[SIM] Vuelo terminado. Alt max: ");
            Serial.print(sim.max_alt, 1); Serial.println(" m");
            Serial.println("[SIM] Reset ESP32 para repetir la simulacion.");
            sim.landed_sent = true;
        }
        break;
    }
}

// ---------------------------------------------------------------------------
// FÍSICA — integración simple a 50Hz
// ---------------------------------------------------------------------------

void updatePhysics(float dt) {
    float v2   = sim.vz * sim.vz;
    float drag = (sim.vz > 0 ? 1.0f : -1.0f) * DRAG_COEFF * v2;
    float az   = sim.az_thrust - GRAVITY - drag;

    sim.vz      += az * dt;
    sim.alt_agl += sim.vz * dt;
    if (sim.alt_agl < 0.0f) sim.alt_agl = 0.0f;

    sim.speed = fabsf(sim.vz) + randNormal(0.3f);
    if (sim.alt_agl > sim.max_alt) sim.max_alt = sim.alt_agl;

    // Densidad del aire — modelo ISA simple
    float T  = 288.15f - 0.0065f * sim.alt_agl;
    sim.air_density = (101325.0f * powf(T / 288.15f, 5.2561f)) / (287.05f * T);

    // Altitud MSL GPS
    sim.gps_alt_msl = 1566.0f + sim.alt_agl;

    // GPS: desplazamiento horizontal durante el vuelo (deriva por viento)
    if (sim.phase >= PHASE_POWERED_1 && sim.phase <= PHASE_DESCENT) {
        sim.lat += 0.000001f * sim.vz * dt;  // Norte
        sim.lon += 0.0000005f * dt;           // Este (deriva leve)
        if (random(0, 10) == 0) {
            sim.gps_updates++;
            sim.hdop = 1.0f + randNormal(0.2f);
            if (sim.hdop < 0.8f) sim.hdop = 0.8f;
        }
    }

    // Actitud — PID proporcional simple que corrige hacia 0
    bool ctrl = (sim.phase == PHASE_POWERED_2 || sim.phase == PHASE_COASTING);

    // Perturbaciones aerodinámicas continuas (más fuertes en propulsión)
    float noise_scale = (sim.phase == PHASE_POWERED_1 || sim.phase == PHASE_POWERED_2)
                        ? 0.002f : 0.0005f;
    sim.pitch_rate += randNormal(noise_scale) - (ctrl ? 2.5f * sim.pitch * dt : 0.0f);
    sim.yaw_rate   += randNormal(noise_scale) - (ctrl ? 2.5f * sim.yaw   * dt : 0.0f);
    sim.roll_rate  += randNormal(noise_scale * 0.5f) - (ctrl ? 1.0f * sim.roll * dt : 0.0f);

    // Amortiguamiento de tasas (simulación de masa e inercia)
    sim.pitch_rate *= 0.94f;
    sim.yaw_rate   *= 0.94f;
    sim.roll_rate  *= 0.96f;

    sim.pitch = wrapAngle(sim.pitch + sim.pitch_rate * dt);
    sim.yaw   = wrapAngle(sim.yaw   + sim.yaw_rate   * dt);
    sim.roll  = wrapAngle(sim.roll  + sim.roll_rate   * dt);

    // Aletas — proporcionales al error, solo cuando el control está activo
    if (ctrl && sim.speed > 30.0f) {
        sim.delta1 = constrain(-1.5f * sim.pitch,        -0.26f, 0.26f);
        sim.delta2 = constrain(-1.5f * sim.yaw,          -0.26f, 0.26f);
        sim.delta3 = constrain( 1.5f * sim.pitch,        -0.26f, 0.26f);
    } else {
        sim.delta1 = sim.delta2 = sim.delta3 = 0.0f;
    }
}

// ---------------------------------------------------------------------------
// CONSTRUCCIÓN Y ENVÍO DE PAQUETES
// ---------------------------------------------------------------------------

uint32_t flightTimeS() {
    if (sim.phase < PHASE_POWERED_1) return 0;
    return (millis() - sim.launch_ms) / 1000;
}

void sendStatus() {
    PktStatus pkt;
    memset(&pkt, 0, sizeof(pkt));

    pkt.flight_phase  = sim.phase;
    pkt.flight_time_s = (uint16_t)flightTimeS();
    pkt.max_altitude  = sim.max_alt;
    pkt.rssi          = (int8_t)(-50 + (int8_t)randNormal(3.0f));
    pkt.seq_rx        = 0;

    // flags: b0=imu_ok b1=baro_ok b2=gps_fix b3=armed b4=ctrl_active
    bool ctrl = (sim.phase == PHASE_POWERED_2 || sim.phase == PHASE_COASTING);
    bool gps  = (sim.phase >= PHASE_POWERED_1);
    pkt.flags  = 0x03;  // imu_ok + baro_ok siempre
    if (gps)        pkt.flags |= 0x04;
    if (sim.armed)  pkt.flags |= 0x08;
    if (ctrl)       pkt.flags |= 0x10;

    // flags2: b0=zupt_active b1=ekf_healthy
    bool zupt = (sim.phase == PHASE_PAD);
    pkt.flags2 = 0x02;  // ekf_healthy siempre (simulación)
    if (zupt) pkt.flags2 |= 0x01;

    sendPacket(PKT_STATUS, (uint8_t*)&pkt, sizeof(pkt));
}

void sendAttitude() {
    PktAttitude pkt;
    memset(&pkt, 0, sizeof(pkt));

    pkt.roll_cdeg       = (int16_t)(sim.roll  * 180.0f / M_PI * 100.0f);
    pkt.pitch_cdeg      = (int16_t)(sim.pitch * 180.0f / M_PI * 100.0f);
    pkt.yaw_cdeg        = (int16_t)(sim.yaw   * 180.0f / M_PI * 100.0f);
    pkt.roll_rate_mrd   = (int16_t)(sim.roll_rate  * 1000.0f);
    pkt.pitch_rate_mrd  = (int16_t)(sim.pitch_rate * 1000.0f);
    pkt.yaw_rate_mrd    = (int16_t)(sim.yaw_rate   * 1000.0f);
    pkt.delta1_cdeg     = (int16_t)(sim.delta1 * 180.0f / M_PI * 100.0f);
    pkt.delta2_cdeg     = (int16_t)(sim.delta2 * 180.0f / M_PI * 100.0f);
    pkt.delta3_cdeg     = (int16_t)(sim.delta3 * 180.0f / M_PI * 100.0f);
    pkt.speed_cms       = (int16_t)(sim.speed * 100.0f);
    pkt.ekf_var_alt_dm2  = (uint8_t)constrain(15, 0, 255);  // σ ≈ 1.5m
    pkt.ekf_var_att_mrad = (uint8_t)constrain(8,  0, 255);  // σ ≈ 8mrad

    sendPacket(PKT_ATTITUDE, (uint8_t*)&pkt, sizeof(pkt));
}

void sendPosition() {
    PktPosition pkt;
    memset(&pkt, 0, sizeof(pkt));

    pkt.altitude_agl   = sim.alt_agl   + randNormal(0.2f);
    pkt.vertical_speed = sim.vz        + randNormal(0.1f);
    pkt.air_density    = sim.air_density;
    pkt.lat_1e7        = (int32_t)(sim.lat * 1e7);
    pkt.lon_1e7        = (int32_t)(sim.lon * 1e7);
    pkt.gps_alt_m      = (int16_t)sim.gps_alt_msl;
    pkt.gps_sats       = sim.gps_sats;
    pkt.sigma_vH_dm    = (uint8_t)constrain((int)(sim.hdop * 5.0f * 10.0f), 0, 255);
    pkt.gps_updates    = sim.gps_updates;

    sendPacket(PKT_POSITION, (uint8_t*)&pkt, sizeof(pkt));
}

void sendHeartbeat() {
    uint8_t payload[2] = { 0xBE, 0xA7 };
    sendPacket(PKT_HEARTBEAT, payload, 2);
}

// ---------------------------------------------------------------------------
// INTERVALOS DE TX POR FASE — igual que el firmware real
// ---------------------------------------------------------------------------

uint32_t intervalStatus() {
    switch (sim.phase) {
        case PHASE_POWERED_1:
        case PHASE_POWERED_2:
        case PHASE_COASTING:  return 100;
        case PHASE_STAGING:
        case PHASE_DESCENT:   return 500;
        case PHASE_LANDED:    return 5000;
        default:              return 1000;
    }
}

uint32_t intervalAttitude() {
    switch (sim.phase) {
        case PHASE_POWERED_1:
        case PHASE_POWERED_2:
        case PHASE_COASTING:  return 100;
        case PHASE_DESCENT:   return 500;
        default:              return 2000;
    }
}

uint32_t intervalPosition() {
    switch (sim.phase) {
        case PHASE_POWERED_1:
        case PHASE_POWERED_2:
        case PHASE_COASTING:  return 200;
        case PHASE_DESCENT:   return 500;
        default:              return 2000;
    }
}

// ---------------------------------------------------------------------------
// PARSER DE COMANDOS UPLINK
// ---------------------------------------------------------------------------

void processUplink(uint8_t type, uint8_t* data, uint8_t len) {
    switch (type) {
        case CMD_ARM:
            sim.armed = true;
            Serial.println("[UPL] CMD_ARM recibido → armado");
            break;
        case CMD_DISARM:
            sim.armed = false;
            Serial.println("[UPL] CMD_DISARM recibido → desarmado");
            break;
        case CMD_FORCE_PHASE:
            if (len >= 1) {
                uint8_t p = data[0];
                Serial.print("[UPL] CMD_FORCE_PHASE → ");
                Serial.println(p < 8 ? PHASE_NAMES[p] : "?");
                sim.phase         = p;
                sim.phase_start_ms = millis();
                if (p == PHASE_POWERED_1 && sim.launch_ms == 0)
                    sim.launch_ms = millis();
            }
            break;
        case CMD_SET_GAINS:
            if (len >= 4) {
                uint8_t axis = data[0];
                float kp = data[1] / 100.0f;
                float ki = data[2] / 100.0f;
                float kd = data[3] / 100.0f;
                const char* axis_name[] = { "Pitch", "Yaw", "Roll" };
                Serial.print("[UPL] CMD_SET_GAINS ");
                Serial.print(axis < 3 ? axis_name[axis] : "?");
                Serial.print(" Kp="); Serial.print(kp, 2);
                Serial.print(" Ki="); Serial.print(ki, 2);
                Serial.print(" Kd="); Serial.println(kd, 2);
            }
            break;
        case CMD_RUNCAM_START:
            Serial.println("[UPL] CMD_RUNCAM_START");
            break;
        case CMD_RUNCAM_STOP:
            Serial.println("[UPL] CMD_RUNCAM_STOP");
            break;
        case CMD_CAL_START:
            Serial.println("[UPL] CMD_CAL_START");
            break;
        case CMD_ENTER_TEST:
            Serial.println("[UPL] CMD_ENTER_TEST (ignorado en simulacion)");
            break;
        default:
            Serial.print("[UPL] Comando desconocido: 0x");
            Serial.println(type, HEX);
            break;
    }
}

void checkUplink() {
    while (Serial.available()) {
        uint8_t b = Serial.read();
        switch (rx_state) {
            case RX_SYNC:
                if (b == SYNC_BYTE) rx_state = RX_TYPE;
                break;
            case RX_TYPE:
                rx_type    = b;
                rx_expected = uplinkPayloadSize(b);
                if (rx_expected == 0xFF) {
                    rx_state = RX_SYNC;  // tipo desconocido
                } else {
                    rx_state = RX_SEQ;
                }
                break;
            case RX_SEQ:
                rx_len   = 0;
                if (rx_expected == 0) {
                    processUplink(rx_type, nullptr, 0);
                    rx_state = RX_SYNC;
                } else {
                    rx_state = RX_PAYLOAD;
                }
                break;
            case RX_PAYLOAD:
                if (rx_len < 32) rx_buf[rx_len++] = b;
                if (rx_len >= rx_expected) {
                    processUplink(rx_type, rx_buf, rx_len);
                    rx_state = RX_SYNC;
                }
                break;
        }
    }
}

// ---------------------------------------------------------------------------
// SETUP / LOOP
// ---------------------------------------------------------------------------

void setup() {
    Serial.begin(115200);
    delay(300);  // Esperar a que la GS abra el puerto

    randomSeed(esp_random());

    sim.phase_start_ms = millis();

    // HANDSHAKE — el serial_worker.py de la GS busca esta cadena exacta
    // antes de empezar a parsear paquetes. Debe ser lo primero que se envía.
    // Si la GS ya está conectada cuando se resetea el ESP32, la recibe
    // en los primeros bytes y el handshake se completa inmediatamente.
    Serial.println("CARONTE_GS_READY");

    Serial.println("=========================================");
    Serial.println("  FAKE TELEMETRY — Caronte V1");
    Serial.println("  Orbital Dynamics");
    Serial.println("=========================================");
    Serial.println("[SIM] Iniciando en PHASE_PAD...");
    Serial.print("[SIM] Duracion PAD: "); Serial.print(DUR_PAD_MS/1000); Serial.println("s");
    Serial.println("[SIM] Conecta la estacion terrena y espera el despegue.");
    Serial.println();
}

void loop() {
    uint32_t now = millis();

    // --- Física a 50Hz ---
    if (now - last_phys_ms >= 20) {
        float dt = (now - last_phys_ms) / 1000.0f;
        last_phys_ms = now;
        updatePhase();
        updatePhysics(dt);
    }

    // --- Uplink ---
    checkUplink();

    // --- Downlink — STATUS ---
    if (now - last_status_ms >= intervalStatus()) {
        last_status_ms = now;
        sendStatus();
    }

    // --- Downlink — ATTITUDE ---
    if (now - last_attitude_ms >= intervalAttitude()) {
        last_attitude_ms = now;
        sendAttitude();
    }

    // --- Downlink — POSITION ---
    if (now - last_position_ms >= intervalPosition()) {
        last_position_ms = now;
        sendPosition();
    }

    // --- HEARTBEAT (solo en PAD y LANDED) ---
    if ((sim.phase == PHASE_PAD || sim.phase == PHASE_LANDED) &&
        now - last_hb_ms >= 1000) {
        last_hb_ms = now;
        sendHeartbeat();
    }

    // --- Debug por Serial cada 1s ---
    if (now - last_debug_ms >= 1000) {
        last_debug_ms = now;
        Serial.print("[SIM] ");
        Serial.print(PHASE_NAMES[sim.phase]);
        Serial.print(" | T+"); Serial.print(flightTimeS()); Serial.print("s");
        Serial.print(" | Alt="); Serial.print(sim.alt_agl, 1); Serial.print("m");
        Serial.print(" | Vz="); Serial.print(sim.vz, 1); Serial.print("m/s");
        Serial.print(" | P="); Serial.print(sim.pitch * 180.0f / M_PI, 1); Serial.print("°");
        Serial.print(" | Y="); Serial.print(sim.yaw   * 180.0f / M_PI, 1); Serial.print("°");
        Serial.println();
    }
}

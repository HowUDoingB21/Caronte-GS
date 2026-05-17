"""
protocol.py — Parser del protocolo de telemetría Caronte V1
Debe mantenerse sincronizado con LoRaTelemetry.h en el firmware.
"""

import struct
from dataclasses import dataclass, field
from typing import Optional
from enum import IntEnum


# ---------------------------------------------------------------------------
# Constantes del protocolo
# ---------------------------------------------------------------------------

SYNC_BYTE = 0xCA

# Tipos de paquete downlink (FC → tierra)
PKT_STATUS         = 0x01
PKT_ATTITUDE       = 0x02
PKT_POSITION       = 0x03
PKT_PYRO_EVENT     = 0x04
PKT_HEARTBEAT      = 0x05
PKT_TEST_RESPONSE  = 0x10

# Comandos uplink (tierra → FC)
CMD_ARM            = 0xA1
CMD_DISARM         = 0xA2
CMD_FORCE_PHASE    = 0xA3
CMD_SET_GAINS      = 0xA4
CMD_ENTER_TEST     = 0xB0
CMD_TEST_SELECT    = 0xB1
CMD_TEST_SET_VEL   = 0xB2
CMD_TEST_NEXT      = 0xB3
CMD_TEST_EXIT      = 0xB4

# Comandos RunCam
CMD_RUNCAM_START   = 0xC0
CMD_RUNCAM_STOP    = 0xC1

# Comandos de calibración IMU
CMD_CAL_START      = 0xD0
CMD_CAL_NEXT       = 0xD1
CMD_CAL_ABORT      = 0xD2
CMD_ZUPT_COMMIT    = 0xD3  # data[0]: 0=solo RAM, 1=RAM+Flash

# Códigos de evento de test
TEST_EVT_MENU      = 0x00
TEST_EVT_START     = 0x01
TEST_EVT_DATA      = 0x02
TEST_EVT_END       = 0x03
TEST_EVT_ERROR     = 0xFF


# ---------------------------------------------------------------------------
# Fases de vuelo (FlightPhase enum del firmware)
# ---------------------------------------------------------------------------

class FlightPhase(IntEnum):
    PAD       = 0
    POWERED_1 = 1
    STAGING   = 2
    POWERED_2 = 3
    COASTING  = 4
    APOGEE    = 5
    DESCENT   = 6
    LANDED    = 7

PHASE_NAMES = {
    FlightPhase.PAD:       "PAD",
    FlightPhase.POWERED_1: "MOTOR 1",
    FlightPhase.STAGING:   "STAGING",
    FlightPhase.POWERED_2: "MOTOR 2",
    FlightPhase.COASTING:  "COASTING",
    FlightPhase.APOGEE:    "APOGEO",
    FlightPhase.DESCENT:   "DESCENSO",
    FlightPhase.LANDED:    "ATERRIZAJE",
}

PHASE_COLORS = {
    FlightPhase.PAD:       "#4a90d9",
    FlightPhase.POWERED_1: "#e67e22",
    FlightPhase.STAGING:   "#f39c12",
    FlightPhase.POWERED_2: "#e74c3c",
    FlightPhase.COASTING:  "#9b59b6",
    FlightPhase.APOGEE:    "#1abc9c",
    FlightPhase.DESCENT:   "#3498db",
    FlightPhase.LANDED:    "#2ecc71",
}


# ---------------------------------------------------------------------------
# Estructuras de datos de telemetría
# ---------------------------------------------------------------------------

@dataclass
class TelemetryState:
    """Estado completo de la FC — se actualiza con cada paquete recibido."""
    # Status
    phase:           FlightPhase = FlightPhase.PAD
    flight_time_s:   float = 0.0
    max_altitude:    float = 0.0
    imu_ok:          bool  = False
    baro_ok:         bool  = False
    gps_fix:         bool  = False
    armed:           bool  = False
    ctrl_active:     bool  = False
    sat_pitch:       bool  = False
    sat_yaw:         bool  = False
    sat_roll:        bool  = False
    zupt_active:     bool  = False
    zupt_stable_s:   float = 0.0   # segundos de quietud acumulados (del paquete STATUS)
    ekf_healthy:     bool  = False
    # EKF uncertainty
    ekf_std_alt:     float = 0.0    # desv. estándar altitud EKF [m]
    ekf_std_att:     float = 0.0    # desv. estándar actitud EKF [rad]

    # Actitud
    roll_deg:        float = 0.0
    pitch_deg:       float = 0.0
    yaw_deg:         float = 0.0
    roll_rate:       float = 0.0
    pitch_rate:      float = 0.0
    yaw_rate:        float = 0.0
    speed_ms:        float = 0.0

    # Aletas
    delta1_deg:      float = 0.0
    delta2_deg:      float = 0.0
    delta3_deg:      float = 0.0

    # Posición
    altitude_agl:    float = 0.0
    vertical_speed:  float = 0.0
    air_density:     float = 1.225

    # GPS
    latitude:        Optional[float] = None
    longitude:       Optional[float] = None
    gps_alt_m:       float = 0.0
    gps_sats:        int   = 0

    # Histórico para gráficas
    alt_history:     list = field(default_factory=list)
    vz_history:      list = field(default_factory=list)
    speed_history:   list = field(default_factory=list)
    time_history:    list = field(default_factory=list)
    MAX_HISTORY:     int  = field(default=600, init=False, repr=False)

    def push_history(self):
        self.alt_history.append(self.altitude_agl)
        self.vz_history.append(self.vertical_speed)
        self.speed_history.append(self.speed_ms)
        self.time_history.append(self.flight_time_s)
        if len(self.alt_history) > self.MAX_HISTORY:
            self.alt_history.pop(0)
            self.vz_history.pop(0)
            self.speed_history.pop(0)
            self.time_history.pop(0)


@dataclass
class PyroEvent:
    channel:      int
    event_type:   int
    flight_time_s: float


@dataclass
class TestMessage:
    test_id:    int
    event_code: int
    msg:        str


# ---------------------------------------------------------------------------
# Parser de paquetes
# ---------------------------------------------------------------------------

class PacketParser:
    """
    Parser de stream binario. Llama a parse_byte() con cada byte recibido.
    Cuando se completa un paquete, retorna un objeto de datos parseado.
    """

    # Formatos struct (little-endian, packed)
    # Deben coincidir exactamente con las structs en LoRaTelemetry.h
    FMT_STATUS   = "<BBHfbBBx"   # phase, flags, flight_time_s, max_alt, rssi, seq_rx, flags2, pad
    FMT_ATTITUDE = "<hhhhhhhhhhBB"   # 10× int16, ekf_var_alt_dm2, ekf_var_att_mrad
    FMT_POSITION = "<fff ii h B B B xxx"  # alt,vz,rho, lat,lon, gps_alt, sats, sigma_vH_dm, gps_updates, pad
    FMT_PYRO     = "<BBH"            # channel, event_type, flight_time_s
    FMT_TEST     = "<BB42s"          # test_id, event_code, msg[42]

    SIZE_STATUS   = struct.calcsize(FMT_STATUS)
    SIZE_ATTITUDE = struct.calcsize(FMT_ATTITUDE)
    SIZE_POSITION = struct.calcsize(FMT_POSITION)
    SIZE_PYRO     = struct.calcsize(FMT_PYRO)
    SIZE_TEST     = struct.calcsize(FMT_TEST)

    PKT_SIZES = {
        PKT_STATUS:        SIZE_STATUS,
        PKT_ATTITUDE:      SIZE_ATTITUDE,
        PKT_POSITION:      SIZE_POSITION,
        PKT_PYRO_EVENT:    SIZE_PYRO,
        PKT_HEARTBEAT:     0,
        PKT_TEST_RESPONSE: SIZE_TEST,
    }

    def __init__(self):
        self._buf   = bytearray()
        self._state = "SYNC"          # SYNC | TYPE | SEQ | PAYLOAD
        self._pkt_type = 0
        self._pkt_seq  = 0
        self._payload_len = 0

    def parse_byte(self, b: int):
        """
        Alimentar un byte. Retorna un objeto parseado si el paquete está
        completo, o None si necesita más datos.
        """
        if self._state == "SYNC":
            if b == SYNC_BYTE:
                self._buf.clear()
                self._state = "TYPE"

        elif self._state == "TYPE":
            if b not in self.PKT_SIZES:
                self._state = "SYNC"   # tipo desconocido — re-sincronizar
                return None
            self._pkt_type = b
            self._payload_len = self.PKT_SIZES[b]
            self._state = "SEQ"

        elif self._state == "SEQ":
            self._pkt_seq = b
            if self._payload_len == 0:
                self._state = "SYNC"
                return self._decode_heartbeat()
            self._buf.clear()
            self._state = "PAYLOAD"

        elif self._state == "PAYLOAD":
            self._buf.append(b)
            if len(self._buf) >= self._payload_len:
                self._state = "SYNC"
                return self._decode(self._pkt_type, bytes(self._buf))

        return None

    def parse_bytes(self, data: bytes):
        """Alimentar múltiples bytes. Retorna lista de paquetes completos."""
        results = []
        for b in data:
            r = self.parse_byte(b)
            if r is not None:
                results.append(r)
        return results

    def _decode(self, pkt_type, payload):
        try:
            if pkt_type == PKT_STATUS:
                return self._decode_status(payload)
            elif pkt_type == PKT_ATTITUDE:
                return self._decode_attitude(payload)
            elif pkt_type == PKT_POSITION:
                return self._decode_position(payload)
            elif pkt_type == PKT_PYRO_EVENT:
                return self._decode_pyro(payload)
            elif pkt_type == PKT_TEST_RESPONSE:
                return self._decode_test(payload)
        except struct.error:
            return None

    def _decode_status(self, p) -> dict:
        phase_b, flags, ft_s, max_alt, rssi, seq_rx, flags2 = struct.unpack(self.FMT_STATUS, p)
        return {
            "type": "STATUS",
            "phase":         phase_b,
            "flags":         flags,
            "flight_time_s": ft_s,
            "max_altitude":  max_alt,
            "rssi":          rssi,
            "imu_ok":        bool(flags & 0x01),
            "baro_ok":       bool(flags & 0x02),
            "gps_fix":       bool(flags & 0x04),
            "armed":         bool(flags & 0x08),
            "ctrl_active":   bool(flags & 0x10),
            "sat_pitch":     bool(flags & 0x20),
            "sat_yaw":       bool(flags & 0x40),
            "sat_roll":      bool(flags & 0x80),
            "zupt_active":   bool(flags2 & 0x01),
            "ekf_healthy":   bool(flags2 & 0x02),
        }

    def _decode_attitude(self, p) -> dict:
        v0,v1,v2,v3,v4,v5,v6,v7,v8,v9,ekf_alt_dm2,ekf_att_mrad = struct.unpack("<hhhhhhhhhhBB", p[:22])
        return {
            "type":         "ATTITUDE",
            "roll_deg":     v0 / 100.0,
            "pitch_deg":    v1 / 100.0,
            "yaw_deg":      v2 / 100.0,
            "roll_rate":    v3 / 1000.0,
            "pitch_rate":   v4 / 1000.0,
            "yaw_rate":     v5 / 1000.0,
            "delta1_deg":   v6 / 100.0,
            "delta2_deg":   v7 / 100.0,
            "delta3_deg":   v8 / 100.0,
            "speed_ms":     v9 / 100.0,
            "ekf_std_alt":  ekf_alt_dm2 / 10.0,   # → metros
            "ekf_std_att":  ekf_att_mrad / 1000.0, # → radianes
        }

    def _decode_position(self, p) -> dict:
        alt, vz, rho, lat7, lon7, gps_alt, sats, svh_dm, gps_upd = struct.unpack("<fffiiHBBB", p[:25])
        return {
            "type":           "POSITION",
            "altitude_agl":   alt,
            "vertical_speed": vz,
            "air_density":    rho,
            "latitude":       lat7 / 1e7 if lat7 != 0 else None,
            "longitude":      lon7 / 1e7 if lon7 != 0 else None,
            "gps_alt_m":      gps_alt,
            "gps_sats":       sats,
            "sigma_vH":       svh_dm / 10.0,
            "gps_updates":    gps_upd,
        }

    def _decode_pyro(self, p) -> dict:
        ch, ev, ft = struct.unpack(self.FMT_PYRO, p)
        return {
            "type":         "PYRO_EVENT",
            "channel":      ch,
            "event_type":   ev,
            "flight_time_s": ft,
        }

    def _decode_heartbeat(self) -> dict:
        return {"type": "HEARTBEAT"}

    def _decode_test(self, p) -> dict:
        test_id, ev_code, msg_raw = struct.unpack(self.FMT_TEST, p)
        msg = msg_raw.rstrip(b'\x00').decode('ascii', errors='replace')
        return {
            "type":       "TEST_RESPONSE",
            "test_id":    test_id,
            "event_code": ev_code,
            "msg":        msg,
        }


# ---------------------------------------------------------------------------
# Constructor de comandos uplink
# ---------------------------------------------------------------------------

class CommandBuilder:
    """Construye paquetes de comando para enviar al ESP32 → E32 → FC."""

    _seq = 0

    @classmethod
    def _packet(cls, cmd_type: int, payload: bytes = b"") -> bytes:
        cls._seq = (cls._seq + 1) & 0xFF
        return bytes([SYNC_BYTE, cmd_type, cls._seq]) + payload

    @classmethod
    def arm(cls)    -> bytes: return cls._packet(CMD_ARM)

    @classmethod
    def disarm(cls) -> bytes: return cls._packet(CMD_DISARM)

    @classmethod
    def force_phase(cls, phase: int) -> bytes:
        return cls._packet(CMD_FORCE_PHASE, bytes([phase]))

    @classmethod
    def set_gains(cls, axis: int, kp: float, ki: float, kd: float) -> bytes:
        # Ganancias codificadas como uint8 × 100 (máx 2.55)
        payload = bytes([
            axis & 0xFF,
            min(255, int(kp * 100)),
            min(255, int(ki * 100)),
            min(255, int(kd * 100)),
        ])
        return cls._packet(CMD_SET_GAINS, payload)

    @classmethod
    def enter_test(cls) -> bytes:
        return cls._packet(CMD_ENTER_TEST)

    @classmethod
    def test_select(cls, test_id: int) -> bytes:
        return cls._packet(CMD_TEST_SELECT, bytes([test_id & 0xFF]))

    @classmethod
    def test_set_velocity(cls, velocity_ms: float) -> bytes:
        vel_cms = int(velocity_ms * 100) & 0xFFFF
        return cls._packet(CMD_TEST_SET_VEL, struct.pack("<H", vel_cms))

    @classmethod
    def test_next(cls) -> bytes:
        return cls._packet(CMD_TEST_NEXT)

    @classmethod
    def test_exit(cls) -> bytes:
        return cls._packet(CMD_TEST_EXIT)

    @classmethod
    def runcam_start(cls) -> bytes:
        return cls._packet(CMD_RUNCAM_START)

    @classmethod
    def runcam_stop(cls) -> bytes:
        return cls._packet(CMD_RUNCAM_STOP)

    @classmethod
    def cal_start(cls) -> bytes:
        return cls._packet(CMD_CAL_START)

    @classmethod
    def cal_next(cls) -> bytes:
        return cls._packet(CMD_CAL_NEXT)

    @classmethod
    def cal_abort(cls) -> bytes:
        return cls._packet(CMD_CAL_ABORT)

    @classmethod
    def zupt_commit(cls, persist_to_flash: bool = False) -> bytes:
        """Aplica el bias ZUPT acumulado a la calibración.
        persist_to_flash=False: solo RAM (seguro, reversible al reiniciar).
        persist_to_flash=True:  RAM + Flash (permanente hasta siguiente cal. 6pos).
        """
        return cls._packet(CMD_ZUPT_COMMIT, bytes([1 if persist_to_flash else 0]))

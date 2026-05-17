"""
telemetry_recorder.py — Grabación de telemetría en CSV en la PC.

Uso:
    recorder = TelemetryRecorder()
    recorder.start()          # abre archivo nuevo
    recorder.write(state)     # llamar en cada paquete relevante
    recorder.stop()           # cierra el archivo

Columnas CSV (una fila por paquete POSITION, enriquecida con el estado actual):
    timestamp_ms, phase, flight_time_s,
    alt_agl_m, vz_ms, speed_ms,
    roll_deg, pitch_deg, yaw_deg,
    roll_rate_rads, pitch_rate_rads, yaw_rate_rads,
    delta1_deg, delta2_deg, delta3_deg,
    lat, lon, gps_alt_m, gps_sats,
    air_density, max_alt_m,
    imu_ok, baro_ok, gps_fix, armed, ctrl_active,
    ekf_healthy, zupt_active, rssi

El archivo se guarda en el directorio del script con el nombre:
    TELEM_YYYYMMDD_HHMMSS.csv
"""

import csv
import os
from datetime import datetime
from time import time


COLUMNS = [
    "timestamp_ms",
    "phase",
    "flight_time_s",
    "alt_agl_m",
    "vz_ms",
    "speed_ms",
    "roll_deg",
    "pitch_deg",
    "yaw_deg",
    "roll_rate_rads",
    "pitch_rate_rads",
    "yaw_rate_rads",
    "delta1_deg",
    "delta2_deg",
    "delta3_deg",
    "lat",
    "lon",
    "gps_alt_m",
    "gps_sats",
    "air_density",
    "max_alt_m",
    "imu_ok",
    "baro_ok",
    "gps_fix",
    "armed",
    "ctrl_active",
    "ekf_healthy",
    "zupt_active",
]

# Directorio de grabación: junto al script
_BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class TelemetryRecorder:
    """Graba telemetría en CSV. Thread-safe para uso desde el hilo GUI."""

    def __init__(self):
        self._file   = None
        self._writer = None
        self._path   = ""
        self._rows   = 0
        self._active = False

    # ------------------------------------------------------------------
    @property
    def is_active(self) -> bool:
        return self._active

    @property
    def rows_written(self) -> int:
        return self._rows

    @property
    def filepath(self) -> str:
        return self._path

    # ------------------------------------------------------------------
    def start(self, directory: str = "") -> str:
        """Abre un nuevo archivo CSV. Retorna la ruta del archivo creado."""
        if self._active:
            self.stop()

        base = directory if directory else _BASE_DIR
        os.makedirs(base, exist_ok=True)

        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        name = f"TELEM_{ts}.csv"
        self._path = os.path.join(base, name)

        self._file   = open(self._path, "w", newline="", encoding="utf-8")
        self._writer = csv.DictWriter(self._file, fieldnames=COLUMNS)
        self._writer.writeheader()
        self._rows   = 0
        self._active = True
        return self._path

    def stop(self):
        """Cierra el archivo actual."""
        if self._file:
            self._file.flush()
            self._file.close()
            self._file   = None
            self._writer = None
        self._active = False

    def write(self, state) -> bool:
        """
        Escribe una fila con el estado actual.
        Llamar cada vez que llega un paquete POSITION (la columna más completa).
        Retorna False si no está grabando.
        """
        if not self._active or self._writer is None:
            return False

        row = {
            "timestamp_ms":    int(time() * 1000),
            "phase":           state.phase.value if hasattr(state.phase, "value") else int(state.phase),
            "flight_time_s":   round(state.flight_time_s, 2),
            "alt_agl_m":       round(state.altitude_agl,  2),
            "vz_ms":           round(state.vertical_speed, 3),
            "speed_ms":        round(state.speed_ms,       3),
            "roll_deg":        round(state.roll_deg,       3),
            "pitch_deg":       round(state.pitch_deg,      3),
            "yaw_deg":         round(state.yaw_deg,        3),
            "roll_rate_rads":  round(state.roll_rate,      5),
            "pitch_rate_rads": round(state.pitch_rate,     5),
            "yaw_rate_rads":   round(state.yaw_rate,       5),
            "delta1_deg":      round(state.delta1_deg,     3),
            "delta2_deg":      round(state.delta2_deg,     3),
            "delta3_deg":      round(state.delta3_deg,     3),
            "lat":             round(state.latitude,       7),
            "lon":             round(state.longitude,      7),
            "gps_alt_m":       round(state.gps_alt_m,      1),
            "gps_sats":        state.gps_sats,
            "air_density":     round(state.air_density,    4),
            "max_alt_m":       round(state.max_altitude,   2),
            "imu_ok":          int(state.imu_ok),
            "baro_ok":         int(state.baro_ok),
            "gps_fix":         int(state.gps_fix),
            "armed":           int(state.armed),
            "ctrl_active":     int(state.ctrl_active),
            "ekf_healthy":     int(state.ekf_healthy),
            "zupt_active":     int(state.zupt_active),
        }
        self._writer.writerow(row)
        self._rows += 1

        # Flush periódico cada 50 filas (~5s a 10Hz) para no perder datos
        if self._rows % 50 == 0:
            self._file.flush()

        return True

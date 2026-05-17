"""
widgets/hud.py — Barra de estado superior con soporte de tema claro/oscuro.
"""

import os
from PyQt6.QtWidgets import QWidget, QHBoxLayout, QVBoxLayout, QLabel, QFrame, QGridLayout
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont, QPixmap
from protocol import PHASE_NAMES, PHASE_COLORS, FlightPhase

LOGO_NIGHT = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "orbital_logo.png")
LOGO_DAY   = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                         "orbital_logo_day.png")

# Colores de fase son los mismos en ambos temas (son parte del estado, no del tema)
PHASE_COLORS_DAY = {
    FlightPhase.PAD:       "#0036AB",
    FlightPhase.POWERED_1: "#b85c00",
    FlightPhase.STAGING:   "#b87800",
    FlightPhase.POWERED_2: "#b52020",
    FlightPhase.COASTING:  "#6a2fa0",
    FlightPhase.APOGEE:    "#0e8a6e",
    FlightPhase.DESCENT:   "#0036AB",
    FlightPhase.LANDED:    "#1a7a3e",
}


def _metric_label(title: str, unit: str = "", width: int = 110):
    frame = QFrame()
    frame.setFixedWidth(width)
    lay = QVBoxLayout(frame)
    lay.setContentsMargins(6, 2, 6, 2)
    lay.setSpacing(0)

    lbl_title = QLabel(title)
    lbl_title.setFont(QFont("Monospace", 7))
    lay.addWidget(lbl_title)

    lbl_val = QLabel(f"--- {unit}" if unit else "---")
    lbl_val.setFont(QFont("Monospace", 13, QFont.Weight.Bold))
    lay.addWidget(lbl_val)

    return frame, lbl_title, lbl_val


class HUDWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(80)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(8)

        # --- Logo ---
        self._logo_lbl = QLabel()
        self._logo_lbl.setFixedSize(64, 64)
        self._logo_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        if os.path.isfile(LOGO_NIGHT):
            pix = QPixmap(LOGO_NIGHT).scaled(
                64, 64,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            self._logo_lbl.setPixmap(pix)
        else:
            self._logo_lbl.setText("OD")
            self._logo_lbl.setFont(QFont("Monospace", 14, QFont.Weight.Bold))
        lay.addWidget(self._logo_lbl)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        lay.addWidget(sep)
        self._sep = sep

        # --- Fase ---
        self._phase_frame = QFrame()
        self._phase_frame.setFixedWidth(120)
        ph_lay = QVBoxLayout(self._phase_frame)
        ph_lay.setContentsMargins(8, 2, 8, 2)
        ph_lay.setSpacing(0)
        self._lbl_phase_title = QLabel("FASE")
        self._lbl_phase_title.setFont(QFont("Monospace", 7))
        ph_lay.addWidget(self._lbl_phase_title)
        self._lbl_phase = QLabel("PAD")
        self._lbl_phase.setFont(QFont("Monospace", 15, QFont.Weight.Bold))
        self._lbl_phase.setStyleSheet("color:white; border:none;")
        ph_lay.addWidget(self._lbl_phase)
        lay.addWidget(self._phase_frame)

        # --- Métricas ---
        metrics = [
            ("ALT AGL", "m",   120), ("Vz",      "m/s", 130),
            ("|V|",     "m/s", 130), ("ROLL",    "°",   100),
            ("PITCH",   "°",   100), ("YAW",     "°",   100),
            ("ALT MAX", "m",   120), ("T VUELO", "s",   110),
        ]
        self._metric_frames  = []
        self._metric_titles  = []
        self._metric_values  = []

        for title, unit, w in metrics:
            f, lt, lv = _metric_label(title, unit, w)
            lay.addWidget(f)
            self._metric_frames.append(f)
            self._metric_titles.append(lt)
            self._metric_values.append(lv)

        (self._v_alt, self._v_vz, self._v_spd,
         self._v_roll, self._v_pitch, self._v_yaw,
         self._v_maxalt, self._v_time) = self._metric_values

        lay.addStretch()

        # --- Indicadores en 2 filas ---
        # Fila 0: IMU  BARO  GPS  ARM
        # Fila 1: LINK  EKF  ZUPT (centrados)
        self._indicators = {}
        ind_widget = QWidget()
        grid = QGridLayout(ind_widget)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(3)

        rows = [
            [("IMU","IMU"), ("BARO","BARO"), ("GPS","GPS"),  ("ARM","ARM")],
            [("LINK","LINK"), ("EKF","EKF"), ("ZUPT","ZUPT")],
        ]
        for r, row_items in enumerate(rows):
            for c, (key, label) in enumerate(row_items):
                ind = QLabel(label)
                ind.setFixedSize(46, 24)
                ind.setAlignment(Qt.AlignmentFlag.AlignCenter)
                ind.setFont(QFont("Monospace", 8, QFont.Weight.Bold))
                grid.addWidget(ind, r, c)
                self._indicators[key] = ind

        lay.addWidget(ind_widget)

        self._theme = None

    def apply_theme(self, t: dict):
        self._theme = t
        self.setStyleSheet(f"background:{t['bg']};")
        self._sep.setStyleSheet(f"color:{t['border']};")

        # Cambiar logo según el tema
        logo_path = LOGO_DAY if t["name"] == "day" else LOGO_NIGHT
        if os.path.isfile(logo_path):
            pix = QPixmap(logo_path).scaled(
                64, 64,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
            self._logo_lbl.setPixmap(pix)
        else:
            # Fallback: usar el logo que exista
            fallback = LOGO_NIGHT if t["name"] == "day" else LOGO_DAY
            if os.path.isfile(fallback):
                pix = QPixmap(fallback).scaled(
                    64, 64,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation)
                self._logo_lbl.setPixmap(pix)

        for f in self._metric_frames:
            f.setStyleSheet(
                f"QFrame {{ background:{t['bg2']}; border:1px solid {t['border']};"
                f"border-radius:6px; }}")
        for lt in self._metric_titles:
            lt.setStyleSheet(f"color:{t['text_dim']}; border:none;")
        for lv in self._metric_values:
            lv.setStyleSheet(f"color:{t['text']}; border:none;")

        self._lbl_phase_title.setStyleSheet(
            "color:rgba(255,255,255,0.7); border:none;")

        # Indicadores apagados
        for ind in self._indicators.values():
            ind.setStyleSheet(
                f"background:{t['indicator_off']}; color:{t['ind_off_text']};"
                "border-radius:4px; border:none;")

    def update_status(self, phase: FlightPhase, flight_time_s: float,
                      altitude: float, vz: float, speed: float,
                      roll: float, pitch: float, yaw: float,
                      max_alt: float,
                      imu_ok: bool, baro_ok: bool, gps_fix: bool,
                      armed: bool, link_ok: bool,
                      ekf_healthy: bool = False, zupt_active: bool = False,
                      ekf_std_alt: float = 0.0, ekf_std_att: float = 0.0):

        t = self._theme
        name = PHASE_NAMES.get(phase, str(phase))

        if t and t["name"] == "day":
            color = PHASE_COLORS_DAY.get(phase, t["phase_bg"])
        else:
            color = PHASE_COLORS.get(phase, "#4a90d9")

        self._lbl_phase.setText(name)
        self._phase_frame.setStyleSheet(
            f"QFrame {{ background:{color}; border-radius:8px; }}")

        self._v_alt.setText(f"{altitude:.1f} m")
        self._v_vz.setText(f"{vz:+.1f} m/s")
        self._v_spd.setText(f"{speed:.1f} m/s")
        self._v_roll.setText(f"{roll:+.1f}°")
        self._v_pitch.setText(f"{pitch:+.1f}°")
        self._v_yaw.setText(f"{yaw:+.1f}°")
        self._v_maxalt.setText(f"{max_alt:.1f} m")
        self._v_time.setText(f"{flight_time_s:.1f} s")

        if not t:
            return

        def _ind(key, active, color_on):
            on  = (f"background:{color_on}; color:white; "
                   "border-radius:4px; border:none; font-weight:bold;")
            off = (f"background:{t['indicator_off']}; color:{t['ind_off_text']};"
                   "border-radius:4px; border:none;")
            self._indicators[key].setStyleSheet(on if active else off)

        _ind("IMU",  imu_ok,   t["ok"])
        _ind("BARO", baro_ok,  t["ok"])
        _ind("GPS",  gps_fix,  t["gps"])
        _ind("ARM",  armed,    t["error"])
        _ind("LINK", link_ok,  t["accent"])
        _ind("EKF",  ekf_healthy, "#FBD644")
        _ind("ZUPT", zupt_active,  "#8957e5")

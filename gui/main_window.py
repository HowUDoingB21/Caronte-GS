import sys
import os
import socket
import json
import subprocess
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PyQt6.QtWidgets import (
    QMainWindow, QWidget, QVBoxLayout, QHBoxLayout,
    QSplitter, QLabel, QPushButton,
    QComboBox, QStatusBar, QFrame
)
from PyQt6.QtCore import Qt, QTimer, pyqtSlot
from PyQt6.QtGui import QFont

from serial_worker       import SerialWorker
from telemetry_recorder  import TelemetryRecorder
from protocol import (TelemetryState, CommandBuilder, FlightPhase,
                      PHASE_NAMES, PKT_STATUS, PKT_ATTITUDE, PKT_POSITION,
                      PKT_PYRO_EVENT, PKT_HEARTBEAT, PKT_TEST_RESPONSE)
from theme import NIGHT, DAY, build_stylesheet

from hud           import HUDWidget
from attitude_3d   import Attitude3DWidget
from fin_display   import FinDisplayWidget
from flight_plot   import FlightPlotWidget
from command_panel import CommandPanel
from event_log     import EventLogWidget

MAP_UDP_PORT   = 54322
MAP_SCRIPT     = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "map_process.py")
TRAJ_UDP_PORT  = 54323
TRAJ_SCRIPT    = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "trajectory_process.py")


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Caronte V1 — Estación de Tierra")
        self.setMinimumSize(1280, 800)

        self._theme = NIGHT
        self._state    = TelemetryState()
        self._worker   = SerialWorker(self)
        self._link_ok  = False
        self._last_pkt_ms = 0
        self._prev_phase  = FlightPhase.PAD
        self._map_process  = None
        self._traj_process = None

        self._map_sock  = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._traj_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

        self._recorder = TelemetryRecorder()

        self._build_ui()
        self._connect_signals()
        self._apply_theme(NIGHT)

        # Timer para detectar pérdida de link (2s sin paquete)
        self._link_timer = QTimer(self)
        self._link_timer.timeout.connect(self._check_link_timeout)
        self._link_timer.start(500)

    # ==================================================================
    # UI
    # ==================================================================
    def _build_ui(self):
        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # HUD superior
        self._hud = HUDWidget()
        root.addWidget(self._hud)

        # Barra de conexión
        root.addWidget(self._build_connection_bar())

        # Splitter principal
        splitter = QSplitter(Qt.Orientation.Horizontal)
        root.addWidget(splitter, stretch=1)

        # Panel izquierdo: 3D + aletas
        left = QWidget()
        left_lay = QVBoxLayout(left)
        left_lay.setContentsMargins(0, 0, 0, 0)
        left_lay.setSpacing(4)

        lbl_3d = QLabel("Actitud 3D")
        lbl_3d.setFont(QFont("Monospace", 9))
        lbl_3d.setStyleSheet("color:#6e7681;")
        left_lay.addWidget(lbl_3d)

        self._attitude_3d = Attitude3DWidget()
        left_lay.addWidget(self._attitude_3d, stretch=3)

        self._fin_display = FinDisplayWidget()
        left_lay.addWidget(self._fin_display, stretch=2)

        splitter.addWidget(left)

        # Panel central: gráficas de vuelo (sin mapa)
        center = QWidget()
        center_lay = QVBoxLayout(center)
        center_lay.setContentsMargins(2, 2, 2, 2)
        self._flight_plot = FlightPlotWidget()
        center_lay.addWidget(self._flight_plot)

        splitter.addWidget(center)

        # Panel derecho: comandos + log
        right = QWidget()
        right_lay = QVBoxLayout(right)
        right_lay.setContentsMargins(0, 0, 0, 0)
        right_lay.setSpacing(4)

        self._cmd_panel = CommandPanel()
        right_lay.addWidget(self._cmd_panel, stretch=3)

        log_lbl = QLabel("Log de eventos")
        log_lbl.setFont(QFont("Monospace", 9))
        log_lbl.setStyleSheet("color:#6e7681;")
        right_lay.addWidget(log_lbl)

        self._event_log = EventLogWidget()
        right_lay.addWidget(self._event_log, stretch=2)

        splitter.addWidget(right)
        splitter.setSizes([320, 620, 340])

        # Status bar
        self._status_bar = QStatusBar()
        self.setStatusBar(self._status_bar)
        self._status_bar.showMessage("Sin conexión")

    def _build_connection_bar(self):
        frame = QFrame()
        self._conn_bar = frame
        frame.setStyleSheet(
            "QFrame { background:#161b22; border:1px solid #30363d; "
            "border-radius:6px; }")
        lay = QHBoxLayout(frame)
        lay.setContentsMargins(8, 4, 8, 4)
        lay.setSpacing(8)

        lay.addWidget(QLabel("Puerto:"))
        self._port_combo = QComboBox()
        self._port_combo.setFixedWidth(120)
        lay.addWidget(self._port_combo)

        btn_refresh = QPushButton("R")
        btn_refresh.setFixedWidth(28)
        btn_refresh.clicked.connect(self._refresh_ports)
        lay.addWidget(btn_refresh)

        self._btn_connect = QPushButton("Conectar")
        self._btn_connect.setFixedWidth(90)
        self._btn_connect.clicked.connect(self._on_connect_toggle)
        lay.addWidget(self._btn_connect)

        self._lbl_link = QLabel("  Sin conexión")
        self._lbl_link.setStyleSheet("color:#555; font-weight:bold;")
        lay.addWidget(self._lbl_link)

        lay.addStretch()

        # RSSI
        self._lbl_rssi = QLabel("RSSI: ---")
        self._lbl_rssi.setStyleSheet("color:#6e7681; font-family:monospace;")
        lay.addWidget(self._lbl_rssi)

        # Botón mapa GPS (proceso externo)
        self._btn_map = QPushButton("Mapa GPS")
        self._btn_map.setFixedWidth(100)
        self._btn_map.clicked.connect(self._toggle_map)
        lay.addWidget(self._btn_map)

        # Botón visor 3D de trayectoria (proceso externo)
        self._btn_traj = QPushButton("Trayectoria 3D")
        self._btn_traj.setFixedWidth(120)
        self._btn_traj.clicked.connect(self._toggle_trajectory)
        lay.addWidget(self._btn_traj)

        # Botón grabación CSV
        self._btn_rec = QPushButton("⏺  Grabar CSV")
        self._btn_rec.setFixedWidth(115)
        self._btn_rec.clicked.connect(self._toggle_recording)
        self._btn_rec.setStyleSheet(
            "QPushButton { background:#1a0a0a; color:#e74c3c; "
            "border:1px solid #5a1a1a; border-radius:4px; font-size:11px; }"
            "QPushButton:hover { background:#5a1a1a; color:white; }")
        lay.addWidget(self._btn_rec)

        # Botón cambio de tema
        self._btn_theme = QPushButton("Modo Día")
        self._btn_theme.setFixedWidth(90)
        self._btn_theme.clicked.connect(self._toggle_theme)
        lay.addWidget(self._btn_theme)

        self._refresh_ports()
        return frame

    # ==================================================================
    # SEÑALES
    # ==================================================================
    def _connect_signals(self):
        self._worker.packet_received.connect(self._on_packet)
        self._worker.connection_changed.connect(self._on_connection_changed)
        self._cmd_panel.send_command.connect(self._send_command)

    # ==================================================================
    # CONEXIÓN
    # ==================================================================
    def _refresh_ports(self):
        self._port_combo.clear()
        for p in SerialWorker.list_ports():
            self._port_combo.addItem(p)

    def _on_connect_toggle(self):
        if self._link_ok or self._worker.isRunning():
            self._worker.disconnect()
            self._btn_connect.setText("Conectar")
        else:
            port = self._port_combo.currentText()
            if port:
                self._btn_connect.setText("Desconectar")
                self._worker.connect(port)

    @pyqtSlot(bool, str)
    def _on_connection_changed(self, connected: bool, msg: str):
        self._link_ok = connected
        color = "#2ecc71" if connected else "#555"
        self._lbl_link.setStyleSheet(f"color:{color}; font-weight:bold;")
        self._lbl_link.setText(f"  {msg}")
        self._status_bar.showMessage(msg)
        self._event_log.log(msg, "OK" if connected else "WARN")
        if not connected:
            self._btn_connect.setText("Conectar")
            self._update_hud()   # Mostrar LINK=off

    def _send_command(self, data: bytes):
        if self._worker.isRunning():
            self._worker.send(data)
        else:
            self._event_log.log("No conectado — comando descartado", "WARN")

    # ==================================================================
    # PROCESAMIENTO DE PAQUETES
    # ==================================================================
    @pyqtSlot(dict)
    def _on_packet(self, pkt: dict):
        from time import time
        self._last_pkt_ms = int(time() * 1000)
        pkt_type = pkt.get("type")

        if pkt_type == "STATUS":
            self._handle_status(pkt)
        elif pkt_type == "ATTITUDE":
            self._handle_attitude(pkt)
        elif pkt_type == "POSITION":
            self._handle_position(pkt)
        elif pkt_type == "PYRO_EVENT":
            self._handle_pyro(pkt)
        elif pkt_type == "HEARTBEAT":
            pass  # Solo sirve para mantener el link vivo
        elif pkt_type == "TEST_RESPONSE":
            self._handle_test(pkt)

        self._update_hud()

    def _handle_status(self, p: dict):
        s = self._state
        new_phase = FlightPhase(p["phase"])

        if new_phase != self._prev_phase:
            name = PHASE_NAMES.get(new_phase, str(new_phase))
            self._event_log.log_phase_change(name, p["flight_time_s"])
            if new_phase == FlightPhase.APOGEE:
                self._flight_plot.mark_apogee(p["flight_time_s"])
            self._cmd_panel.on_phase_change(new_phase)   # auto-switch tab
            self._prev_phase = new_phase

        s.phase         = new_phase
        s.flight_time_s = p["flight_time_s"]
        s.max_altitude  = p["max_altitude"]
        s.imu_ok        = p["imu_ok"]
        s.baro_ok       = p["baro_ok"]
        s.gps_fix       = p["gps_fix"]

        prev_armed = s.armed
        s.armed     = p["armed"]
        if s.armed != prev_armed:
            self._event_log.log(
                "Sistema ARMADO" if s.armed else "Sistema DESARMADO",
                "ARMED" if s.armed else "DISARMED")

        s.ctrl_active  = p["ctrl_active"]
        s.zupt_active  = p["zupt_active"]
        s.ekf_healthy  = p["ekf_healthy"]
        self._lbl_rssi.setText(f"RSSI: {p['rssi']} dBm")

        # Actualizar panel ZUPT con estado actual — los botones de commit
        # se habilitan solo cuando zupt_active==True y stable_s >= 10s.
        # bx/by/bz no vienen en el paquete STATUS — se muestran como 0.0
        # ya que el paquete de actitud no incluye el bias ZUPT directamente.
        # Cuando se implemente un paquete de diagnóstico dedicado, actualizar aquí.
        self._cmd_panel.update_zupt_status(
            zupt_active = s.zupt_active,
            stable_s    = s.zupt_stable_s,
            bx=0.0, by=0.0, bz=0.0,
        )

    def _handle_attitude(self, p: dict):
        s = self._state
        s.roll_deg   = p["roll_deg"]
        s.pitch_deg  = p["pitch_deg"]
        s.yaw_deg    = p["yaw_deg"]
        s.roll_rate  = p["roll_rate"]
        s.pitch_rate = p["pitch_rate"]
        s.yaw_rate   = p["yaw_rate"]
        s.delta1_deg = p["delta1_deg"]
        s.delta2_deg = p["delta2_deg"]
        s.delta3_deg = p["delta3_deg"]
        s.speed_ms   = p["speed_ms"]

        self._attitude_3d.update_attitude(s.roll_deg, s.pitch_deg, s.yaw_deg)
        self._fin_display.update_fins(s.delta1_deg, s.delta2_deg,
                                      s.delta3_deg, 0.0,
                                      s.sat_pitch or s.sat_yaw or s.sat_roll)

    def _handle_position(self, p: dict):
        s = self._state
        s.altitude_agl   = p["altitude_agl"]
        s.vertical_speed = p["vertical_speed"]
        s.air_density    = p["air_density"]
        s.latitude       = p["latitude"]
        s.longitude      = p["longitude"]
        s.gps_alt_m      = p["gps_alt_m"]
        s.gps_sats       = p["gps_sats"]
        s.sigma_vH       = p["sigma_vH"]
        s.gps_updates    = p["gps_updates"]

        s.push_history()
        self._flight_plot.update_data(
            s.time_history, s.alt_history,
            s.vz_history, s.speed_history)

        if s.latitude and s.longitude:
            self._send_map_position(s.latitude, s.longitude, s.altitude_agl)

        # Enviar al visor 3D (coordenadas relativas al punto de lanzamiento)
        self._send_trajectory(s)

        # Grabar fila CSV si la grabación está activa
        if self._recorder.is_active:
            self._recorder.write(s)
            self._btn_rec.setText(
                f"⏹  {self._recorder.rows_written} filas")

    def _handle_pyro(self, p: dict):
        ch = p["channel"]
        ft = p["flight_time_s"]
        self._event_log.log_pyro(ch, ft)

    def _handle_test(self, p: dict):
        msg = p.get("msg", "")
        if msg:
            self._event_log.log_test(msg)

    def _toggle_theme(self):
        self._apply_theme(DAY if self._theme["name"] == "night" else NIGHT)

    def _apply_theme(self, t: dict):
        self._theme = t
        self.setStyleSheet(build_stylesheet(t))

        # HUD
        self._hud.apply_theme(t)

        # Barra de conexión
        self._conn_bar.setStyleSheet(
            f"QFrame {{ background:{t['bg2']}; border:1px solid {t['border']};"
            f"border-radius:6px; }}")
        self._lbl_rssi.setStyleSheet(
            f"color:{t['text_dim']}; font-family:monospace;")

        # Botón mapa
        self._btn_map.setStyleSheet(
            f"QPushButton {{ background:{t['bg3']}; color:{t['accent']};"
            f"font-weight:bold; border:1px solid {t['accent']}; border-radius:5px; }}"
            f"QPushButton:hover {{ background:{t['accent']}; color:white; }}")

        # Botón tema — muestra la acción contraria
        if t["name"] == "night":
            self._btn_theme.setText("Modo Día")
            self._btn_theme.setStyleSheet(
                f"QPushButton {{ background:#FBD644; color:#1A1A1A; font-weight:bold;"
                f"border:none; border-radius:5px; }}"
                f"QPushButton:hover {{ background:#f5ca20; }}")
        else:
            self._btn_theme.setText("Modo Noche")
            self._btn_theme.setStyleSheet(
                f"QPushButton {{ background:#1A1A1A; color:#FBD644; font-weight:bold;"
                f"border:1px solid #FBD644; border-radius:5px; }}"
                f"QPushButton:hover {{ background:#2a2a2a; }}")

        # Status bar
        self._status_bar.setStyleSheet(
            f"QStatusBar {{ background:{t['bg2']}; color:{t['text_dim']}; }}")

        # Flight plot
        self._flight_plot.apply_theme(t)

        # Event log
        self._event_log.apply_theme(t)

        # Command panel
        self._cmd_panel.apply_theme(t)

        # Fin display
        self._fin_display.apply_theme(t)

    def _toggle_map(self):
        if self._map_process and self._map_process.poll() is None:
            self._map_process.terminate()
            self._map_process = None
            self._btn_map.setText("Mapa GPS")
        else:
            try:
                self._map_process = subprocess.Popen(
                    [sys.executable, MAP_SCRIPT],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self._btn_map.setText("Cerrar Mapa")
            except Exception as e:
                self._event_log.log(f"Error abriendo mapa: {e}", "ERROR")

    def _send_map_position(self, lat, lon, alt):
        if self._map_process and self._map_process.poll() is None:
            try:
                data = json.dumps({"type":"position","lat":lat,"lon":lon,"alt":alt})
                self._map_sock.sendto(data.encode(), ('127.0.0.1', MAP_UDP_PORT))
            except Exception:
                pass

    # ------------------------------------------------------------------
    def _toggle_trajectory(self):
        if self._traj_process and self._traj_process.poll() is None:
            self._traj_process.terminate()
            self._traj_process = None
            self._btn_traj.setText("Trayectoria 3D")
        else:
            try:
                self._traj_process = subprocess.Popen(
                    [sys.executable, TRAJ_SCRIPT],
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                self._btn_traj.setText("Cerrar Trayectoria")
            except Exception as e:
                self._event_log.log(f"Error abriendo visor 3D: {e}", "ERROR")

    def _send_trajectory(self, s):
        """Envía posición y actitud al visor 3D por UDP."""
        if not (self._traj_process and self._traj_process.poll() is None):
            return
        try:
            # Coordenadas relativas al lanzamiento:
            # x = Este, y = Norte aproximado (usamos alt_agl como Z)
            # Para posición horizontal usamos lat/lon convertidos a metros
            # respecto al primer punto recibido.
            if not hasattr(self, "_traj_origin"):
                if s.latitude and s.longitude:
                    self._traj_origin = (s.latitude, s.longitude)
                else:
                    return

            lat0, lon0 = self._traj_origin
            dlat = (s.latitude  - lat0) * 111320.0
            dlon = (s.longitude - lon0) * 111320.0 * abs(
                __import__("math").cos(__import__("math").radians(lat0)))

            data = json.dumps({
                "type":  "position",
                "x":     round(dlon, 2),
                "y":     round(dlat, 2),
                "z":     round(s.altitude_agl, 2),
                "roll":  round(s.roll_deg  * 3.14159 / 180.0, 4),
                "pitch": round(s.pitch_deg * 3.14159 / 180.0, 4),
                "yaw":   round(s.yaw_deg   * 3.14159 / 180.0, 4),
                "phase": s.phase.value if hasattr(s.phase, "value") else int(s.phase),
            })
            self._traj_sock.sendto(data.encode(), ("127.0.0.1", TRAJ_UDP_PORT))
        except Exception:
            pass

    # ------------------------------------------------------------------
    def _toggle_recording(self):
        if self._recorder.is_active:
            self._recorder.stop()
            self._btn_rec.setText("⏺  Grabar CSV")
            self._btn_rec.setStyleSheet(
                "QPushButton { background:#1a0a0a; color:#e74c3c; "
                "border:1px solid #5a1a1a; border-radius:4px; font-size:11px; }"
                "QPushButton:hover { background:#5a1a1a; color:white; }")
            self._event_log.log(
                f"Grabación detenida — {self._recorder.filepath}", "OK")
        else:
            path = self._recorder.start()
            self._btn_rec.setText("⏹  0 filas")
            self._btn_rec.setStyleSheet(
                "QPushButton { background:#0d2a1a; color:#2ecc71; "
                "border:1px solid #1a7a3e; border-radius:4px; font-size:11px; "
                "font-weight:bold; }"
                "QPushButton:hover { background:#1a7a3e; color:white; }")
            self._event_log.log(f"Grabando en: {path}", "OK")

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        if self._map_process:
            self._map_process.terminate()
        if self._traj_process:
            self._traj_process.terminate()
        self._map_sock.close()
        self._traj_sock.close()
        if self._recorder.is_active:
            self._recorder.stop()
        super().closeEvent(event)

    # ==================================================================
    # HUD + LINK WATCHDOG
    # ==================================================================
    def _update_hud(self):
        s = self._state
        self._hud.update_status(
            phase=s.phase, flight_time_s=s.flight_time_s,
            altitude=s.altitude_agl, vz=s.vertical_speed,
            speed=s.speed_ms, roll=s.roll_deg, pitch=s.pitch_deg,
            yaw=s.yaw_deg, max_alt=s.max_altitude,
            imu_ok=s.imu_ok, baro_ok=s.baro_ok, gps_fix=s.gps_fix,
            armed=s.armed, link_ok=self._link_ok,
            ekf_healthy=s.ekf_healthy, zupt_active=s.zupt_active,
        )

    def _check_link_timeout(self):
        from time import time
        if self._worker.isRunning() and self._last_pkt_ms > 0:
            elapsed = int(time() * 1000) - self._last_pkt_ms
            if elapsed > 2000 and self._link_ok:
                self._link_ok = False
                self._lbl_link.setStyleSheet("color:#e74c3c; font-weight:bold;")
                self._lbl_link.setText("  Link perdido")
                self._event_log.log("Link LoRa perdido (>2s sin paquete)", "ERROR")
                self._update_hud()

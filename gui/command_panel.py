"""
command_panel.py — Panel de comandos hacia la FC.

Layout:
  ┌─────────────────────────┐
  │  ARMAR      DESARM      │  ← siempre visible
  ├──────────┬──────────────┤
  │  RAMPA   │   VUELO      │  ← tabs auto-seleccionados por fase
  │──────────┴──────────────│
  │ RAMPA: RunCam           │
  │        Cal IMU          │
  │        ZUPT             │
  │        Debug (fase/test)│
  │                         │
  │ VUELO: PID gains        │
  └─────────────────────────┘

El tab activo cambia automáticamente al recibir actualizaciones de fase:
  PAD / LANDED  → RAMPA
  POWERED_* / COASTING / APOGEE / DESCENT  → VUELO
"""

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QGroupBox,
    QPushButton, QLabel, QDoubleSpinBox, QComboBox,
    QTabWidget,
)
from PyQt6.QtCore import pyqtSignal
from PyQt6.QtGui import QFont
from protocol import (CommandBuilder, FlightPhase, PHASE_NAMES,
                       CMD_RUNCAM_START, CMD_RUNCAM_STOP,
                       CMD_CAL_START, CMD_CAL_NEXT, CMD_CAL_ABORT,
                       CMD_ZUPT_COMMIT)


# Fases consideradas "en vuelo" → tab VUELO
_FLIGHT_PHASES = {
    FlightPhase.POWERED_1, FlightPhase.STAGING,
    FlightPhase.POWERED_2, FlightPhase.COASTING,
    FlightPhase.APOGEE,    FlightPhase.DESCENT,
}

TAB_RAMPA  = 0
TAB_VUELO  = 1
TAB_DEBUG  = 2


def _btn(text, color_bg, color_hover, height=36, bold=True):
    b = QPushButton(text)
    b.setMinimumHeight(height)
    weight = "bold" if bold else "normal"
    b.setStyleSheet(
        f"QPushButton {{ background:{color_bg}; color:white; font-weight:{weight};"
        f"border-radius:5px; font-size:12px; border:none; }}"
        f"QPushButton:hover {{ background:{color_hover}; }}"
        f"QPushButton:pressed {{ background:#0d1117; }}"
        f"QPushButton:disabled {{ background:#2a2a3a; color:#555; }}")
    return b



class CommandPanel(QWidget):
    send_command = pyqtSignal(bytes)

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(6)

        # ── Arming — siempre visible ──────────────────────────────────
        root.addWidget(self._build_arming_group())

        # ── Tabs ─────────────────────────────────────────────────────
        self._tabs = QTabWidget()
        self._tabs.setStyleSheet("""
            QTabWidget::pane  { border: 1px solid #30363d; border-radius: 5px; }
            QTabBar::tab      { background:#161b22; color:#8b949e;
                                padding:5px 14px; border-radius:4px 4px 0 0;
                                font-size:11px; font-weight:bold;
                                border:1px solid #30363d; border-bottom:none; }
            QTabBar::tab:selected { background:#21262d; color:#c9d1d9; }
            QTabBar::tab:hover    { background:#1c2128; }
        """)

        self._tabs.addTab(self._build_rampa_tab(),  "✦  RAMPA")
        self._tabs.addTab(self._build_vuelo_tab(),  "⚡  VUELO")
        self._tabs.addTab(self._build_debug_tab(),  "🛠  DEBUG")
        root.addWidget(self._tabs)

    # ==================================================================
    # TAB RAMPA
    # ==================================================================
    def _build_rampa_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 6)
        lay.setSpacing(6)

        lay.addWidget(self._build_runcam_group())
        lay.addWidget(self._build_cal_group())
        lay.addWidget(self._build_zupt_group())
        lay.addStretch()
        return w

    # ==================================================================
    # TAB VUELO
    # ==================================================================
    def _build_vuelo_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 6)
        lay.setSpacing(6)

        lay.addWidget(self._build_pid_group())
        lay.addStretch()
        return w

    # ==================================================================
    # TAB DEBUG
    # ==================================================================
    def _build_debug_tab(self) -> QWidget:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(4, 6, 4, 6)
        lay.setSpacing(6)
        lay.addWidget(self._build_phase_group())
        lay.addWidget(self._build_test_group())
        lay.addStretch()
        return w

    # ==================================================================
    # GRUPOS
    # ==================================================================

    def _build_arming_group(self):
        grp = QGroupBox("Sistema")
        lay = QHBoxLayout(grp)
        lay.setSpacing(6)

        self._btn_arm    = _btn("ARMAR",  "#c0392b", "#e74c3c", height=40)
        self._btn_disarm = _btn("DESARM", "#27ae60", "#2ecc71", height=40)
        self._btn_arm.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.arm()))
        self._btn_disarm.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.disarm()))
        lay.addWidget(self._btn_arm)
        lay.addWidget(self._btn_disarm)
        return grp

    # ------------------------------------------------------------------
    def _build_runcam_group(self):
        grp = QGroupBox("RunCam")
        lay = QHBoxLayout(grp)

        self._btn_rec_start = _btn("REC  START", "#a93226", "#c0392b", height=32)
        self._btn_rec_start.setStyleSheet(
            "QPushButton { background:#1a0a0a; color:#e74c3c; font-weight:bold;"
            "border:2px solid #c0392b; border-radius:5px; font-size:12px; }"
            "QPushButton:hover { background:#c0392b; color:white; }")
        self._btn_rec_start.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.runcam_start()))

        self._btn_rec_stop = _btn("REC  STOP", "#555", "#666", height=32)
        self._btn_rec_stop.setStyleSheet(
            "QPushButton { background:#1a1a1a; color:#888; font-weight:bold;"
            "border:2px solid #444; border-radius:5px; font-size:12px; }"
            "QPushButton:hover { background:#555; color:#ccc; }")
        self._btn_rec_stop.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.runcam_stop()))

        lay.addWidget(self._btn_rec_start)
        lay.addWidget(self._btn_rec_stop)
        return grp

    # ------------------------------------------------------------------
    def _build_cal_group(self):
        grp = QGroupBox("Calibración IMU (6 posiciones)")
        lay = QVBoxLayout(grp)
        lay.setSpacing(3)

        self._cal_status_lbl = QLabel("Inactiva — solo en PAD + desarmado")
        self._cal_status_lbl.setFont(QFont("Monospace", 8))
        self._cal_status_lbl.setStyleSheet("color:#6e7681;")
        self._cal_status_lbl.setWordWrap(True)
        lay.addWidget(self._cal_status_lbl)

        row = QHBoxLayout()
        row.setSpacing(4)

        btn_start = _btn("Iniciar Cal", "#1a4a3a", "#1a7a3e", height=28)
        btn_start.setStyleSheet(
            "QPushButton { background:#0d2a1a; color:#2ecc71; font-weight:bold;"
            "border:1px solid #1a7a3e; border-radius:5px; font-size:11px; }"
            "QPushButton:hover { background:#1a7a3e; color:white; }")
        btn_start.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.cal_start()))

        self._btn_cal_next = _btn("Siguiente", "#1a3a5c", "#1f6feb", height=28)
        self._btn_cal_next.setStyleSheet(
            "QPushButton { background:#0d1a2e; color:#4a90d9; font-weight:bold;"
            "border:1px solid #1f6feb; border-radius:5px; font-size:11px; }"
            "QPushButton:hover { background:#1f6feb; color:white; }")
        self._btn_cal_next.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.cal_next()))

        btn_abort = _btn("Abortar", "#3a1a1a", "#7b241c", height=28)
        btn_abort.setStyleSheet(
            "QPushButton { background:#1a0a0a; color:#888; font-weight:bold;"
            "border:1px solid #444; border-radius:5px; font-size:11px; }"
            "QPushButton:hover { background:#7b241c; color:white; }")
        btn_abort.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.cal_abort()))

        row.addWidget(btn_start)
        row.addWidget(self._btn_cal_next)
        row.addWidget(btn_abort)
        lay.addLayout(row)
        return grp

    def update_cal_status(self, msg: str):
        self._cal_status_lbl.setText(msg)

    # ------------------------------------------------------------------
    def _build_zupt_group(self):
        grp = QGroupBox("ZUPT — Bias del giróscopo")
        lay = QVBoxLayout(grp)
        lay.setSpacing(3)

        self._zupt_status_lbl = QLabel("Esperando convergencia...")
        self._zupt_status_lbl.setFont(QFont("Monospace", 8))
        self._zupt_status_lbl.setStyleSheet("color:#8b949e;")
        self._zupt_status_lbl.setWordWrap(True)
        lay.addWidget(self._zupt_status_lbl)

        row = QHBoxLayout()
        row.setSpacing(4)

        self._btn_zupt_ram = _btn("Confirmar (RAM)", "#1a3a5c", "#1f6feb", height=28)
        self._btn_zupt_ram.setStyleSheet(
            "QPushButton { background:#0d1a2e; color:#4a90d9; font-weight:bold;"
            "border:1px solid #1f6feb; border-radius:5px; font-size:11px; }"
            "QPushButton:hover { background:#1f6feb; color:white; }"
            "QPushButton:disabled { background:#111; color:#444; border-color:#333; }")
        self._btn_zupt_ram.setToolTip(
            "Aplica el bias ZUPT a la calibración en RAM.\n"
            "Se pierde al reiniciar la FC. Seguro de usar.")
        self._btn_zupt_ram.setEnabled(False)
        self._btn_zupt_ram.clicked.connect(
            lambda: self.send_command.emit(
                CommandBuilder.zupt_commit(persist_to_flash=False)))

        self._btn_zupt_flash = _btn("Confirmar + Flash", "#2a1a3a", "#6e40c9", height=28)
        self._btn_zupt_flash.setStyleSheet(
            "QPushButton { background:#150d1f; color:#8957e5; font-weight:bold;"
            "border:1px solid #6e40c9; border-radius:5px; font-size:11px; }"
            "QPushButton:hover { background:#6e40c9; color:white; }"
            "QPushButton:disabled { background:#111; color:#444; border-color:#333; }")
        self._btn_zupt_flash.setToolTip(
            "Aplica el bias ZUPT y lo guarda en Flash.\n"
            "Permanente hasta la próxima calibración de 6 posiciones.\n"
            "Solo usar cuando el cohete lleva > 10s completamente estático.")
        self._btn_zupt_flash.setEnabled(False)
        self._btn_zupt_flash.clicked.connect(
            lambda: self.send_command.emit(
                CommandBuilder.zupt_commit(persist_to_flash=True)))

        row.addWidget(self._btn_zupt_ram)
        row.addWidget(self._btn_zupt_flash)
        lay.addLayout(row)
        return grp

    def update_zupt_status(self, zupt_active: bool, stable_s: float,
                            bx: float, by: float, bz: float):
        if not zupt_active:
            self._zupt_status_lbl.setText("ZUPT inactivo (movimiento detectado)")
            self._zupt_status_lbl.setStyleSheet("color:#6e7681;")
            self._btn_zupt_ram.setEnabled(False)
            self._btn_zupt_flash.setEnabled(False)
        else:
            mag = (bx**2 + by**2 + bz**2) ** 0.5
            color = "#2ecc71" if mag < 0.01 else ("#f39c12" if mag < 0.03 else "#e74c3c")
            self._zupt_status_lbl.setText(
                f"Estable {stable_s:.1f}s | "
                f"Δ {bx*1000:.2f} / {by*1000:.2f} / {bz*1000:.2f} mrad/s")
            self._zupt_status_lbl.setStyleSheet(f"color:{color};")
            ready = stable_s >= 10.0
            self._btn_zupt_ram.setEnabled(ready)
            self._btn_zupt_flash.setEnabled(ready)

    # ------------------------------------------------------------------
    def _build_phase_group(self):
        grp = QGroupBox("Forzar Fase (debug)")
        lay = QHBoxLayout(grp)

        self._phase_combo = QComboBox()
        self._phase_combo.setStyleSheet(
            "QComboBox { background:#161b22; color:#c9d1d9; border:1px solid #30363d;"
            "border-radius:3px; padding:2px 6px; font-size:11px; }"
            "QComboBox::drop-down { border:none; }"
            "QComboBox QAbstractItemView { background:#161b22; color:#c9d1d9; }")
        for ph in FlightPhase:
            self._phase_combo.addItem(PHASE_NAMES[ph], ph.value)
        lay.addWidget(self._phase_combo)

        btn = _btn("Enviar", "#30363d", "#444d56", height=28, bold=False)
        btn.clicked.connect(lambda: self.send_command.emit(
            CommandBuilder.force_phase(self._phase_combo.currentData())))
        lay.addWidget(btn)
        return grp

    # ------------------------------------------------------------------
    def _build_test_group(self):
        grp = QGroupBox("Modo de Prueba")
        lay = QVBoxLayout(grp)
        lay.setSpacing(4)

        self._btn_enter_test = _btn("Entrar a Test Mode", "#4a2a8a", "#6e40c9", height=30)
        self._btn_enter_test.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.enter_test()))
        lay.addWidget(self._btn_enter_test)

        # Selección de test
        row2 = QHBoxLayout()
        row2.setSpacing(4)
        lbl = QLabel("Test:")
        lbl.setFont(QFont("Monospace", 8))
        lbl.setStyleSheet("color:#6e7681;")
        row2.addWidget(lbl)

        self._test_combo = QComboBox()
        self._test_combo.setStyleSheet(
            "QComboBox { background:#161b22; color:#c9d1d9; border:1px solid #30363d;"
            "border-radius:3px; padding:2px 6px; font-size:11px; }"
            "QComboBox::drop-down { border:none; }"
            "QComboBox QAbstractItemView { background:#161b22; color:#c9d1d9; }")
        for name, val in [
                ("1 — Actitud", 1), ("2 — Servo sweep", 2),
                ("3 — Sensor dump", 3), ("4 — Continuidad pyro", 4),
                ("5 — LoRa link", 5), ("6 — Dry run", 6),
                ("0 — Reset/Salir", 0)]:
            self._test_combo.addItem(name, val)
        row2.addWidget(self._test_combo)

        btn_sel = _btn("Iniciar", "#30363d", "#444d56", height=28, bold=False)
        btn_sel.clicked.connect(lambda: self.send_command.emit(
            CommandBuilder.test_select(self._test_combo.currentData())))
        row2.addWidget(btn_sel)
        lay.addLayout(row2)

        # Velocidad simulada
        row3 = QHBoxLayout()
        row3.setSpacing(4)
        lbl2 = QLabel("Vel sim:")
        lbl2.setFont(QFont("Monospace", 8))
        lbl2.setStyleSheet("color:#6e7681;")
        row3.addWidget(lbl2)

        self._vel_spin = QDoubleSpinBox()
        self._vel_spin.setRange(10, 500)
        self._vel_spin.setValue(80)
        self._vel_spin.setSuffix(" m/s")
        self._vel_spin.setDecimals(0)
        self._vel_spin.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
        self._vel_spin.setFont(QFont("Monospace", 9))
        self._vel_spin.setStyleSheet(
            "QDoubleSpinBox { background:#161b22; color:#c9d1d9;"
            "border:1px solid #30363d; border-radius:3px; padding:1px 4px; }")
        row3.addWidget(self._vel_spin)

        btn_vel = _btn("Set", "#30363d", "#444d56", height=28, bold=False)
        btn_vel.clicked.connect(lambda: self.send_command.emit(
            CommandBuilder.test_set_velocity(self._vel_spin.value())))
        row3.addWidget(btn_vel)
        lay.addLayout(row3)

        # Next / Exit
        row4 = QHBoxLayout()
        row4.setSpacing(4)
        btn_next = _btn("Next",      "#1f6feb", "#388bfd", height=30)
        btn_exit = _btn("Exit test", "#5a2020", "#a04040", height=30)
        btn_next.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.test_next()))
        btn_exit.clicked.connect(
            lambda: self.send_command.emit(CommandBuilder.test_exit()))
        row4.addWidget(btn_next)
        row4.addWidget(btn_exit)
        lay.addLayout(row4)

        return grp

    # ------------------------------------------------------------------
    def _build_pid_group(self):
        grp = QGroupBox("Ganancias PID (en vuelo)")
        lay = QVBoxLayout(grp)
        lay.setSpacing(4)

        self._pid_spins: dict[int, tuple] = {}
        for name, axis_id in [("Pitch", 0), ("Yaw", 1), ("Roll", 2)]:
            row = QHBoxLayout()
            row.setSpacing(4)

            lbl = QLabel(name)
            lbl.setFixedWidth(34)
            lbl.setFont(QFont("Monospace", 9))
            row.addWidget(lbl)

            spins = []
            for prefix in ["Kp", "Ki", "Kd"]:
                lbl2 = QLabel(prefix)
                lbl2.setFixedWidth(18)
                lbl2.setFont(QFont("Monospace", 8))
                lbl2.setStyleSheet("color:#6e7681;")
                row.addWidget(lbl2)

                sp = QDoubleSpinBox()
                sp.setRange(0, 9.99)
                sp.setSingleStep(0.05)
                sp.setDecimals(2)
                sp.setFixedWidth(58)
                sp.setButtonSymbols(QDoubleSpinBox.ButtonSymbols.NoButtons)
                sp.setFont(QFont("Monospace", 9))
                sp.setStyleSheet(
                    "QDoubleSpinBox { background:#161b22; color:#c9d1d9;"
                    "border:1px solid #30363d; border-radius:3px; padding:1px 4px; }")
                if prefix == "Kp":   sp.setValue(1.0)
                elif prefix == "Kd": sp.setValue(0.1)
                row.addWidget(sp)
                spins.append(sp)

            btn_send = _btn("TX", "#1f6feb", "#388bfd", height=24, bold=False)
            btn_send.setFixedWidth(32)
            kp, ki, kd = spins
            btn_send.clicked.connect(
                lambda _, a=axis_id, p=kp, i=ki, d=kd:
                self.send_command.emit(
                    CommandBuilder.set_gains(a, p.value(), i.value(), d.value())))
            row.addWidget(btn_send)

            lay.addLayout(row)
            self._pid_spins[axis_id] = tuple(spins)

        return grp

    # ==================================================================
    # API PÚBLICA
    # ==================================================================

    def on_phase_change(self, phase: FlightPhase):
        """Cambia el tab activo según la fase — solo entre RAMPA y VUELO.
        El tab DEBUG nunca se selecciona automáticamente."""
        current = self._tabs.currentIndex()
        if current == TAB_DEBUG:
            return   # el operador lo abrió manualmente, no interrumpir
        if phase in _FLIGHT_PHASES:
            self._tabs.setCurrentIndex(TAB_VUELO)
        else:
            self._tabs.setCurrentIndex(TAB_RAMPA)

    def update_cal_status(self, msg: str):
        self._cal_status_lbl.setText(msg)

    def apply_theme(self, t: dict):
        self._btn_arm.setStyleSheet(
            f"QPushButton {{ background:{t['btn_arm']}; color:white; font-weight:bold;"
            f"border-radius:5px; font-size:13px; border:none; }}"
            f"QPushButton:hover {{ background:{t['btn_arm_h']}; }}")
        self._btn_disarm.setStyleSheet(
            f"QPushButton {{ background:{t['btn_disarm']}; color:white; font-weight:bold;"
            f"border-radius:5px; font-size:13px; border:none; }}"
            f"QPushButton:hover {{ background:{t['btn_disarm_h']}; }}")
        self._btn_enter_test.setStyleSheet(
            f"QPushButton {{ background:{t['btn_test']}; color:white; font-weight:bold;"
            f"border-radius:5px; border:none; }}"
            f"QPushButton:hover {{ background:{t['btn_test_h']}; }}")

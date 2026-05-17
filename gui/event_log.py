"""
widgets/event_log.py — Log de eventos con colores por tipo.
"""

from PyQt6.QtWidgets import QWidget, QVBoxLayout, QTextEdit, QPushButton, QHBoxLayout
from PyQt6.QtGui import QTextCursor, QColor, QFont
from PyQt6.QtCore import Qt
from datetime import datetime


LOG_COLORS = {
    "INFO":    "#c9d1d9",
    "OK":      "#2ecc71",
    "WARN":    "#f39c12",
    "ERROR":   "#e74c3c",
    "PYRO":    "#e74c3c",
    "PHASE":   "#4a90d9",
    "TEST":    "#9b59b6",
    "GPS":     "#1abc9c",
    "ARMED":   "#e67e22",
    "DISARMED":"#27ae60",
}


class EventLogWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self._text = QTextEdit()
        self._text.setReadOnly(True)
        self._text.setFont(QFont("Monospace", 9))
        self._text.setStyleSheet(
            "QTextEdit { background:#0d1117; color:#c9d1d9; "
            "border:1px solid #30363d; border-radius:4px; }")
        layout.addWidget(self._text)

        btn_clear = QPushButton("Limpiar log")
        btn_clear.setFixedHeight(22)
        btn_clear.clicked.connect(self._text.clear)
        layout.addWidget(btn_clear)

    def log(self, msg: str, level: str = "INFO"):
        ts = datetime.now().strftime("%H:%M:%S.%f")[:-3]
        color = LOG_COLORS.get(level, "#c9d1d9")

        cursor = self._text.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.End)

        html = (f'<span style="color:#555">[{ts}]</span> '
                f'<span style="color:{color};font-weight:bold">[{level}]</span> '
                f'<span style="color:{color}">{msg}</span><br>')
        cursor.insertHtml(html)

        # Auto-scroll al final
        self._text.setTextCursor(cursor)
        self._text.ensureCursorVisible()

    def log_phase_change(self, phase_name: str, flight_time_s: float):
        self.log(f"FASE → {phase_name}  (t={flight_time_s:.1f}s)", "PHASE")

    def log_pyro(self, channel: int, flight_time_s: float):
        names = {1: "Pyro1 (Recuperación)", 2: "Pyro2", 3: "Pyro3",
                 4: "Pyro4 (Separación)"}
        self.log(f"⚡ {names.get(channel, f'Pyro{channel}')} DISPARADO "
                 f"t={flight_time_s:.1f}s", "PYRO")

    def log_test(self, msg: str):
        self.log(msg, "TEST")

    def apply_theme(self, t: dict):
        self._text.setStyleSheet(
            f"QTextEdit {{ background:{t['bg2']}; color:{t['text']};"
            f"border:1px solid {t['border']}; border-radius:4px; }}")

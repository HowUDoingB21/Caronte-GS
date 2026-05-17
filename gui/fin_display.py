"""
widgets/fin_display.py — Diagrama de deflexión de las 4 aletas.
"""

import math
from PyQt6.QtWidgets import QWidget
from PyQt6.QtGui import QPainter, QColor, QPen, QFont, QBrush
from PyQt6.QtCore import Qt, QRectF, QPointF


class FinDisplayWidget(QWidget):
    """
    Vista trasera del cohete mostrando las 4 aletas en configuración de cruz.
    Cada aleta se dibuja con su ángulo de deflexión actual.
    """

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 220)
        self._deltas = [0.0, 0.0, 0.0, 0.0]   # grados, aletas 1-4
        self._saturated = False
        self._delta_max = 15.0

    def update_fins(self, d1: float, d2: float, d3: float, d4: float = 0.0,
                    saturated: bool = False):
        self._deltas = [d1, d2, d3, d4]
        self._saturated = saturated
        self.update()

    def paintEvent(self, event):
        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        r_body = min(w, h) * 0.14
        r_fin  = min(w, h) * 0.38

        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Fondo
        bg = getattr(self, '_bg_color', None)
        p.fillRect(self.rect(), bg if bg else QColor("#1a1a2e"))

        # Cuerpo del cohete (círculo central)
        body_color = QColor("#e74c3c") if self._saturated else QColor("#4a90d9")
        p.setPen(QPen(body_color, 2))
        p.setBrush(QBrush(QColor(30, 40, 60)))
        p.drawEllipse(QPointF(cx, cy), r_body, r_body)

        # Label central
        p.setPen(QPen(Qt.GlobalColor.white))
        font = QFont("Monospace", 7)
        p.setFont(font)
        p.drawText(QRectF(cx - 20, cy - 7, 40, 14),
                   Qt.AlignmentFlag.AlignCenter, "REAR")

        # Posiciones angulares de las 4 aletas (vista trasera)
        # Aleta1=arriba(270°), Aleta2=derecha(0°), Aleta3=abajo(90°), Aleta4=izq(180°)
        fin_angles_deg = [270.0, 0.0, 90.0, 180.0]
        fin_labels = ["1", "2", "3", "4"]

        for i, (base_ang, delta, label) in enumerate(
                zip(fin_angles_deg, self._deltas, fin_labels)):

            base_rad = math.radians(base_ang)

            # Punto de anclaje (donde la aleta sale del cuerpo)
            ax = cx + r_body * math.cos(base_rad)
            ay = cy + r_body * math.sin(base_rad)

            # Dirección de la aleta con deflexión aplicada
            fin_ang = math.radians(base_ang + delta)
            tip_x = cx + r_fin * math.cos(fin_ang)
            tip_y = cy + r_fin * math.sin(fin_ang)

            # Color según saturación o deflexión
            ratio = abs(delta) / self._delta_max
            if self._saturated and ratio > 0.95:
                color = QColor("#e74c3c")
            elif ratio > 0.6:
                color = QColor("#f39c12")
            else:
                color = QColor("#2ecc71")

            # Aleta (línea gruesa + área rellena)
            pen = QPen(color, 5, Qt.PenStyle.SolidLine,
                       Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawLine(QPointF(ax, ay), QPointF(tip_x, tip_y))

            # Línea de referencia (posición neutra, tenue)
            ref_x = cx + r_fin * math.cos(base_rad)
            ref_y = cy + r_fin * math.sin(base_rad)
            pen_ref = QPen(QColor(100, 100, 100, 120), 1,
                           Qt.PenStyle.DashLine)
            p.setPen(pen_ref)
            p.drawLine(QPointF(ax, ay), QPointF(ref_x, ref_y))

            # Label + valor
            lx = cx + (r_fin + 18) * math.cos(base_rad)
            ly = cy + (r_fin + 18) * math.sin(base_rad)
            p.setPen(QPen(color))
            font_lbl = QFont("Monospace", 8, QFont.Weight.Bold)
            p.setFont(font_lbl)
            p.drawText(QRectF(lx - 22, ly - 9, 44, 18),
                       Qt.AlignmentFlag.AlignCenter,
                       f"F{label}\n{delta:+.1f}°")

        p.end()

    def apply_theme(self, t: dict):
        from PyQt6.QtGui import QColor
        self._bg_color = QColor(t['bg'])
        self.update()

"""
widgets/flight_plot.py — Gráficas de altitud y velocidades.
Y-axis con rango fijo que crece pero nunca se reduce, evitando
el re-escalado constante que dificulta leer la gráfica en vuelo.
"""

import pyqtgraph as pg
from PyQt6.QtWidgets import QWidget, QVBoxLayout
from PyQt6.QtCore import Qt
import numpy as np

pg.setConfigOptions(antialias=True, background="#0d1117", foreground="#c9d1d9")

# Rango mínimo inicial del eje Y — la gráfica nunca será más pequeña que esto
ALT_MIN_RANGE  = 50.0    # metros
VEL_MIN_RANGE  = 20.0    # m/s


class FlightPlotWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(300)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        # Rango máximo visto hasta ahora — solo crece, nunca baja
        self._alt_max_seen = ALT_MIN_RANGE
        self._vel_max_seen = VEL_MIN_RANGE

        # --- Gráfica de altitud ---
        self._plot_alt = pg.PlotWidget(title="Altitud AGL [m]")
        self._plot_alt.setLabel("left", "Alt", units="m")
        self._plot_alt.setLabel("bottom", "Tiempo", units="s")
        self._plot_alt.showGrid(x=True, y=True, alpha=0.3)
        self._plot_alt.setMouseEnabled(x=True, y=False)   # solo scroll horizontal
        self._plot_alt.setYRange(0, ALT_MIN_RANGE, padding=0.05)
        self._plot_alt.enableAutoRange(axis='x')
        self._plot_alt.disableAutoRange(axis='y')
        self._curve_alt = self._plot_alt.plot(
            pen=pg.mkPen(color="#4a90d9", width=2))
        layout.addWidget(self._plot_alt, stretch=3)

        # --- Gráfica de velocidades ---
        self._plot_vel = pg.PlotWidget(title="Velocidades [m/s]")
        self._plot_vel.setLabel("left", "Vel", units="m/s")
        self._plot_vel.setLabel("bottom", "Tiempo", units="s")
        self._plot_vel.showGrid(x=True, y=True, alpha=0.3)
        self._plot_vel.setMouseEnabled(x=True, y=False)
        self._plot_vel.setYRange(-VEL_MIN_RANGE, VEL_MIN_RANGE, padding=0.05)
        self._plot_vel.enableAutoRange(axis='x')
        self._plot_vel.disableAutoRange(axis='y')
        self._plot_vel.addLegend(offset=(-10, 10))

        self._curve_vz  = self._plot_vel.plot(
            pen=pg.mkPen(color="#2ecc71", width=2), name="Vz")
        self._curve_spd = self._plot_vel.plot(
            pen=pg.mkPen(color="#e67e22", width=2), name="|V|")
        layout.addWidget(self._plot_vel, stretch=3)

        # Línea de apogeo
        self._apogee_line = pg.InfiniteLine(
            angle=90, movable=False,
            pen=pg.mkPen(color="#1abc9c", width=1,
                         style=Qt.PenStyle.DashLine))
        self._plot_alt.addItem(self._apogee_line)
        self._apogee_line.setVisible(False)

    def update_data(self, time_hist: list, alt_hist: list,
                    vz_hist: list, spd_hist: list):
        if not time_hist:
            return
        t   = np.array(time_hist)
        alt = np.array(alt_hist)
        vz  = np.array(vz_hist)
        spd = np.array(spd_hist)

        self._curve_alt.setData(t, alt)
        self._curve_vz.setData(t, vz)
        self._curve_spd.setData(t, spd)

        # Actualizar rango Y solo si los datos superan el máximo visto
        new_alt_max = max(float(alt.max()) * 1.15, ALT_MIN_RANGE)
        if new_alt_max > self._alt_max_seen:
            self._alt_max_seen = new_alt_max
            self._plot_alt.setYRange(0, self._alt_max_seen, padding=0)

        vel_extreme = max(float(np.abs(vz).max()), float(spd.max()), VEL_MIN_RANGE) * 1.15
        if vel_extreme > self._vel_max_seen:
            self._vel_max_seen = vel_extreme
            self._plot_vel.setYRange(-self._vel_max_seen * 0.5,
                                      self._vel_max_seen, padding=0)

    def mark_apogee(self, t: float):
        self._apogee_line.setValue(t)
        self._apogee_line.setVisible(True)

    def clear(self):
        self._alt_max_seen = ALT_MIN_RANGE
        self._vel_max_seen = VEL_MIN_RANGE
        self._curve_alt.setData([], [])
        self._curve_vz.setData([], [])
        self._curve_spd.setData([], [])
        self._plot_alt.setYRange(0, ALT_MIN_RANGE, padding=0.05)
        self._plot_vel.setYRange(-VEL_MIN_RANGE, VEL_MIN_RANGE, padding=0.05)
        self._apogee_line.setVisible(False)

    def apply_theme(self, t: dict):
        import pyqtgraph as pg
        from PyQt6.QtGui import QColor
        for plot in [self._plot_alt, self._plot_vel]:
            plot.setBackground(t['plot_bg'])
            for axis in ['left', 'bottom']:
                ax = plot.getAxis(axis)
                ax.setPen(pg.mkPen(color=t['plot_fg']))
                ax.setTextPen(pg.mkPen(color=t['plot_fg']))
                ax.label.setDefaultTextColor(QColor(t['plot_fg']))

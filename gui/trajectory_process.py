"""
trajectory_process.py — Visor 3D de trayectoria del cohete.
Proceso independiente, lanzado desde la estación terrena.
Recibe datos de posición y actitud por UDP (puerto 54323).

Dependencias: PyQt6, pyqtgraph (ya instalado por la GS para Attitude3DWidget)

Protocolo UDP (JSON):
  {"type":"position", "x":0.0, "y":0.0, "z":0.0,
   "roll":0.0, "pitch":0.0, "yaw":0.0, "phase":0}
  {"type":"clear"}

  Coordenadas: x=Este [m], y=Norte [m], z=Arriba [m]
  Origen = punto de lanzamiento
"""

import sys
import os
import socket
import json
import math

os.environ["QT_OPENGL"] = "desktop"

import numpy as np

from PyQt6.QtWidgets import (QApplication, QWidget, QVBoxLayout,
                               QHBoxLayout, QLabel, QPushButton)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

import pyqtgraph.opengl as gl
from pyqtgraph.Qt import QtCore
import pyqtgraph as pg

UDP_PORT = 54323

# Colores por fase (coinciden con PHASE_COLORS de la GS)
PHASE_COLORS = {
    0: (0.29, 0.56, 0.89, 1.0),   # PAD      — azul
    1: (0.91, 0.30, 0.24, 1.0),   # POWERED1 — rojo
    2: (0.95, 0.61, 0.07, 1.0),   # STAGING  — naranja
    3: (0.91, 0.30, 0.24, 1.0),   # POWERED2 — rojo
    4: (0.18, 0.80, 0.44, 1.0),   # COASTING — verde
    5: (0.18, 0.80, 0.44, 1.0),   # APOGEE   — verde
    6: (0.56, 0.35, 0.90, 1.0),   # DESCENT  — morado
    7: (0.43, 0.43, 0.43, 1.0),   # LANDED   — gris
}

TRAIL_MAX_POINTS = 2000   # máximo de puntos en la estela


# =============================================================================
# Geometría del cohete (flecha + cuerpo simplificado)
# =============================================================================
def _make_rocket_mesh():
    """Retorna (verts, faces, colors) para un cohete estilizado apuntando a +Z."""
    # Cuerpo cilíndrico + cono nariz
    N = 8   # segmentos angulares
    r = 0.8   # radio del cuerpo [m, escala visual]
    h_body = 4.0
    h_nose = 2.5

    verts = []
    faces = []

    # Base del cuerpo (anillo inferior)
    for i in range(N):
        a = 2 * math.pi * i / N
        verts.append([r * math.cos(a), r * math.sin(a), 0.0])
    # Anillo superior del cuerpo
    for i in range(N):
        a = 2 * math.pi * i / N
        verts.append([r * math.cos(a), r * math.sin(a), h_body])
    # Ápice del cono
    verts.append([0.0, 0.0, h_body + h_nose])

    apex_idx = 2 * N

    # Caras del cilindro
    for i in range(N):
        j = (i + 1) % N
        faces.append([i, j, N + j])
        faces.append([i, N + j, N + i])

    # Caras del cono
    for i in range(N):
        j = (i + 1) % N
        faces.append([N + i, N + j, apex_idx])

    verts  = np.array(verts,  dtype=np.float32)
    faces  = np.array(faces,  dtype=np.uint32)
    colors = np.ones((len(faces), 4), dtype=np.float32)
    colors[:, 0] = 0.93
    colors[:, 1] = 0.27
    colors[:, 2] = 0.27   # rojo Caronte

    return verts, faces, colors


# =============================================================================
# Ventana principal
# =============================================================================
class TrajectoryWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Caronte V1 — Trayectoria 3D")
        self.setMinimumSize(760, 620)
        self.setStyleSheet("background:#0d1117;")

        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 4)
        root.setSpacing(4)

        # ── Barra superior ────────────────────────────────────────────
        bar = QHBoxLayout()
        bar.setSpacing(8)

        lbl = QLabel("Trayectoria 3D — Caronte V1")
        lbl.setFont(QFont("Monospace", 10, QFont.Weight.Bold))
        lbl.setStyleSheet("color:#c9d1d9;")
        bar.addWidget(lbl)
        bar.addStretch()

        self._lbl_stats = QLabel("Sin datos")
        self._lbl_stats.setFont(QFont("Monospace", 9))
        self._lbl_stats.setStyleSheet("color:#8b949e;")
        bar.addWidget(self._lbl_stats)

        # Toggle "Seguir cohete" — verde cuando activo, gris cuando el
        # usuario tomó control manual. Un click en la vista lo desactiva.
        self._follow = True
        self._btn_follow = QPushButton("⊙  Seguir cohete")
        self._btn_follow.setFixedHeight(26)
        self._btn_follow.setFixedWidth(130)
        self._btn_follow.setCheckable(True)
        self._btn_follow.setChecked(True)
        self._btn_follow.clicked.connect(self._on_follow_toggled)
        self._update_follow_style()
        bar.addWidget(self._btn_follow)

        btn_clear = QPushButton("Limpiar")
        btn_clear.setFixedWidth(72)
        btn_clear.setFixedHeight(26)
        btn_clear.setStyleSheet(
            "QPushButton { background:#21262d; color:#8b949e; border:1px solid #30363d;"
            "border-radius:4px; font-size:11px; }"
            "QPushButton:hover { background:#30363d; color:#c9d1d9; }")
        btn_clear.clicked.connect(self._clear)
        bar.addWidget(btn_clear)

        root.addLayout(bar)

        # ── Vista 3D ──────────────────────────────────────────────────
        # Subclase que detecta CUALQUIER interacción de cámara del usuario
        # (arrastre, rueda) y desactiva el follow antes de procesarla,
        # para que el movimiento manual no sea sobreescrito en el siguiente frame.
        class _TrackableView(gl.GLViewWidget):
            def __init__(self_inner, *a, **kw):
                super().__init__(*a, **kw)
                self_inner._owner = None
            def _disable(self_inner):
                if self_inner._owner and self_inner._owner._follow:
                    self_inner._owner._set_follow(False)
            def mousePressEvent(self_inner, ev):
                self_inner._disable()
                super().mousePressEvent(ev)
            def mouseMoveEvent(self_inner, ev):
                self_inner._disable()
                super().mouseMoveEvent(ev)
            def wheelEvent(self_inner, ev):
                self_inner._disable()
                super().wheelEvent(ev)

        self._view = _TrackableView()
        self._view._owner = self
        self._view.setBackgroundColor((13, 17, 23, 255))
        self._view.setCameraPosition(distance=500, elevation=15, azimuth=225)
        root.addWidget(self._view, stretch=1)

        # ── Leyenda de fases ──────────────────────────────────────────
        legend = QHBoxLayout()
        legend.setSpacing(12)
        phase_names = ["PAD", "POWERED 1", "STAGING", "POWERED 2",
                       "COASTING", "APOGEE", "DESCENT", "LANDED"]
        for i, name in enumerate(phase_names):
            c = PHASE_COLORS[i]
            dot = QLabel("●")
            dot.setFont(QFont("Monospace", 9))
            dot.setStyleSheet(
                f"color: rgb({int(c[0]*255)},{int(c[1]*255)},{int(c[2]*255)});")
            lbl2 = QLabel(name)
            lbl2.setFont(QFont("Monospace", 8))
            lbl2.setStyleSheet("color:#6e7681;")
            legend.addWidget(dot)
            legend.addWidget(lbl2)
        legend.addStretch()
        root.addLayout(legend)

        # ── Escena 3D ─────────────────────────────────────────────────
        self._setup_scene()

        # ── Estado interno ────────────────────────────────────────────
        self._trail_pts    = []    # lista de np.array([x,y,z])
        self._trail_phases = []    # fase en cada punto
        self._trail_items  = []    # GLLinePlotItem por segmento de color
        # Auto-follow
        self._follow_dist   = 500.0   # distancia suavizada [m]
        self._rocket_pos    = pg.Vector(0, 0, 0)   # posición actual del cohete

        # ── UDP ───────────────────────────────────────────────────────
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.bind(("127.0.0.1", UDP_PORT))
        self._sock.setblocking(False)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(50)   # 20Hz

    # ------------------------------------------------------------------
    def _setup_scene(self):
        """Construye la escena estática: cuadrícula, ejes, marcador de lanzamiento."""

        # Cuadrícula en el plano XY (suelo)
        grid = gl.GLGridItem()
        grid.setSize(x=600, y=600, z=0)
        grid.setSpacing(x=50, y=50, z=50)
        grid.setColor((40, 50, 60, 180))
        self._view.addItem(grid)

        # Ejes de referencia — X=Este(rojo), Y=Norte(verde), Z=Arriba(azul)
        axis_len = 60.0
        for vec, col in [
            ([axis_len, 0, 0], (220, 60,  60,  200)),
            ([0, axis_len, 0], (60,  200, 80,  200)),
            ([0, 0, axis_len], (60,  120, 220, 200)),
        ]:
            pts = np.array([[0, 0, 0], vec], dtype=np.float32)
            line = gl.GLLinePlotItem(pos=pts, color=col, width=2.5, antialias=True)
            self._view.addItem(line)

        # Marcador de lanzamiento (círculo en el suelo)
        N = 40
        angles = np.linspace(0, 2 * math.pi, N)
        r = 5.0
        launch_ring = np.column_stack([
            r * np.cos(angles), r * np.sin(angles),
            np.zeros(N)
        ]).astype(np.float32)
        ring_item = gl.GLLinePlotItem(
            pos=launch_ring,
            color=(46, 204, 113, 200),
            width=2.0, antialias=True)
        self._view.addItem(ring_item)

        # Cohete (mesh)
        verts, faces, colors = _make_rocket_mesh()
        self._rocket = gl.GLMeshItem(
            vertexes=verts, faces=faces, faceColors=colors,
            smooth=False, drawEdges=False)
        self._rocket.setVisible(False)   # oculto hasta recibir datos
        self._view.addItem(self._rocket)

    # ------------------------------------------------------------------
    def _poll(self):
        """Lee todos los datagramas UDP pendientes, procesa el más reciente."""
        last = None
        try:
            while True:
                data, _ = self._sock.recvfrom(4096)
                last = json.loads(data.decode())
        except (BlockingIOError, OSError):
            pass

        if last is None:
            return

        if last.get("type") == "clear":
            self._clear()
        elif last.get("type") == "position":
            self._update(last)

    # ------------------------------------------------------------------
    def _update(self, d: dict):
        x     = float(d.get("x",     0.0))
        y     = float(d.get("y",     0.0))
        z     = float(d.get("z",     0.0))
        roll  = float(d.get("roll",  0.0))
        pitch = float(d.get("pitch", 0.0))
        yaw   = float(d.get("yaw",   0.0))
        phase = int(d.get("phase",   0))

        # ── Actualizar posición del mesh del cohete ───────────────────
        self._rocket.setVisible(True)
        self._rocket.resetTransform()

        # El mesh apunta a +Z; rotamos para que apunte en la dirección real.
        # Orden: yaw(Z) → pitch(Y) → roll(X)
        self._rocket.rotate(math.degrees(yaw),   0, 0, 1, local=True)
        self._rocket.rotate(math.degrees(pitch), 0, 1, 0, local=True)
        self._rocket.rotate(math.degrees(roll),  1, 0, 0, local=True)
        self._rocket.translate(x, y, z)

        # ── Estela ────────────────────────────────────────────────────
        pt = np.array([x, y, z], dtype=np.float32)
        self._trail_pts.append(pt)
        self._trail_phases.append(phase)

        # Mantener máximo TRAIL_MAX_POINTS
        if len(self._trail_pts) > TRAIL_MAX_POINTS:
            self._trail_pts    = self._trail_pts[-TRAIL_MAX_POINTS:]
            self._trail_phases = self._trail_phases[-TRAIL_MAX_POINTS:]

        self._rebuild_trail()

        # ── Auto-follow ───────────────────────────────────────────────
        alt_max = max(p[2] for p in self._trail_pts) if self._trail_pts else 0

        # Guardar posición actual del cohete para el follow
        self._rocket_pos = pg.Vector(x, y, z)

        if self._follow:
            self._do_follow(x, y, z, alt_max)

        self._lbl_stats.setText(
            f"x={x:+.1f}m  y={y:+.1f}m  z={z:.1f}m  |  "
            f"Alt max: {alt_max:.1f}m  |  Puntos: {len(self._trail_pts)}")

    # ------------------------------------------------------------------
    def _do_follow(self, x: float, y: float, z: float, alt_max: float):
        """Centra la cámara exactamente en el cohete.
        La distancia se calcula para que quepan el cohete Y el suelo en pantalla."""
        # Distancia = separación cohete-suelo * factor de margen.
        # Con el cohete en el centro del viewport y esta distancia,
        # el suelo (z=0) y el espacio encima del cohete quedan en cuadro.
        target_dist = max(150.0, z * 2.8)

        # EMA rápida (α=0.15) — responde en ~0.4s a cambios de altitud
        self._follow_dist = 0.85 * self._follow_dist + 0.15 * target_dist

        opts = self._view.cameraParams()
        self._view.setCameraPosition(
            distance  = self._follow_dist,
            elevation = opts.get("elevation", 15),
            azimuth   = opts.get("azimuth",   225),
        )
        # Centro = posición 3D del cohete → siempre en el centro del viewport
        self._view.opts["center"] = pg.Vector(x, y, z)
        self._view.update()

    def _set_follow(self, enabled: bool):
        self._follow = enabled
        self._btn_follow.setChecked(enabled)
        self._update_follow_style()

    def _on_follow_toggled(self, checked: bool):
        self._follow = checked
        self._update_follow_style()
        # Si se reactiva el follow, recuperar la distancia actual para
        # no producir un salto brusco
        if checked:
            opts = self._view.cameraParams()
            self._follow_dist = opts.get("distance", 500.0)

    def _update_follow_style(self):
        if self._follow:
            self._btn_follow.setStyleSheet(
                "QPushButton { background:#0d2a1a; color:#2ecc71; font-weight:bold;"
                "border:1px solid #1a7a3e; border-radius:4px; font-size:11px; }"
                "QPushButton:hover { background:#1a7a3e; color:white; }"
                "QPushButton:checked { background:#0d2a1a; }")
        else:
            self._btn_follow.setStyleSheet(
                "QPushButton { background:#21262d; color:#6e7681;"
                "border:1px solid #30363d; border-radius:4px; font-size:11px; }"
                "QPushButton:hover { background:#30363d; color:#c9d1d9; }")

    # ------------------------------------------------------------------
    def _rebuild_trail(self):
        """Reconstruye los GLLinePlotItem de la estela, agrupando por fase."""
        # Quitar items anteriores
        for item in self._trail_items:
            self._view.removeItem(item)
        self._trail_items.clear()

        if len(self._trail_pts) < 2:
            return

        pts    = self._trail_pts
        phases = self._trail_phases

        # Segmentar la estela en tramos de color uniforme
        seg_start = 0
        for i in range(1, len(pts)):
            if phases[i] != phases[seg_start] or i == len(pts) - 1:
                end = i + 1 if i == len(pts) - 1 else i
                seg_pts = np.array(pts[seg_start:end], dtype=np.float32)
                c = PHASE_COLORS.get(phases[seg_start], (0.7, 0.7, 0.7, 1.0))

                # Degradado de opacidad: los puntos más antiguos son más transparentes
                alpha_start = 0.15
                alpha_end   = 0.90
                n = len(seg_pts)
                alphas = np.linspace(alpha_start, alpha_end, n)

                colors = np.ones((n, 4), dtype=np.float32)
                colors[:, 0] = c[0]
                colors[:, 1] = c[1]
                colors[:, 2] = c[2]
                colors[:, 3] = alphas

                item = gl.GLLinePlotItem(
                    pos=seg_pts, color=colors,
                    width=2.5, antialias=True, mode="line_strip")
                self._view.addItem(item)
                self._trail_items.append(item)
                seg_start = i

    # ------------------------------------------------------------------
    def _clear(self):
        for item in self._trail_items:
            self._view.removeItem(item)
        self._trail_items.clear()
        self._trail_pts.clear()
        self._trail_phases.clear()
        self._rocket.setVisible(False)
        self._lbl_stats.setText("Sin datos")

    # ------------------------------------------------------------------
    def closeEvent(self, event):
        self._timer.stop()
        self._sock.close()
        super().closeEvent(event)


# =============================================================================
if __name__ == "__main__":
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL)
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    w = TrajectoryWindow()
    w.show()
    sys.exit(app.exec())

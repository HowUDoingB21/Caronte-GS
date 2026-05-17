"""
attitude_3d.py — Visor 3D con pyqtgraph GL directo en la ventana principal.
Sin conflicto D3D11 porque WebEngine ya no está en este proceso.
"""

import os
import sys
import numpy as np
import pyqtgraph.opengl as gl
from PyQt6.QtWidgets import QWidget, QVBoxLayout, QSizePolicy
from PyQt6.QtCore import Qt


MODEL_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                          "caronte_v1.stl")


# ---------------------------------------------------------------------------
# Loaders
# ---------------------------------------------------------------------------

def _load_stl(path):
    with open(path, 'rb') as f:
        header = f.read(80)
    if header.lstrip().startswith(b'solid'):
        verts = []
        with open(path) as f:
            for line in f:
                s = line.strip()
                if s.startswith('vertex'):
                    p = s.split()
                    verts.append([float(p[1]), float(p[2]), float(p[3])])
        v = np.array(verts, dtype=np.float32)
        return v, np.arange(len(v), dtype=np.uint32).reshape(-1, 3)
    else:
        with open(path, 'rb') as f:
            f.read(80)
            n = int.from_bytes(f.read(4), 'little')
            data = np.frombuffer(f.read(n * 50), dtype=np.uint8)
        verts = np.frombuffer(
            data.reshape(n, 50)[:, 12:48].tobytes(),
            dtype=np.float32).reshape(-1, 3)
        return verts, np.arange(len(verts), dtype=np.uint32).reshape(-1, 3)


def _load_obj(path):
    verts, faces = [], []
    with open(path) as f:
        for line in f:
            s = line.strip()
            if s.startswith('v '):
                p = s.split()
                verts.append([float(p[1]), float(p[2]), float(p[3])])
            elif s.startswith('f '):
                idx = [int(p.split('/')[0]) - 1 for p in s.split()[1:]]
                for i in range(1, len(idx) - 1):
                    faces.append([idx[0], idx[i], idx[i + 1]])
    return np.array(verts, dtype=np.float32), np.array(faces, dtype=np.uint32)


def _make_procedural():
    segs, rb, hb, hn = 12, 0.08, 1.0, 0.35
    angles = np.linspace(0, 2 * np.pi, segs, endpoint=False)
    verts, faces = [], []
    for a in angles:
        verts += [[rb*np.cos(a), rb*np.sin(a), 0],
                  [rb*np.cos(a), rb*np.sin(a), hb]]
    for i in range(segs):
        i0, i1 = i*2, ((i+1)%segs)*2
        faces += [[i0, i0+1, i1], [i1, i0+1, i1+1]]
    tip = len(verts); verts.append([0, 0, hb+hn])
    ring = len(verts)
    for a in angles:
        verts.append([rb*np.cos(a), rb*np.sin(a), hb])
    for i in range(segs):
        faces.append([tip, ring+i, ring+(i+1)%segs])
    for fa in [0, 90, 180, 270]:
        ang = np.radians(fa)
        cx, cy = rb*np.cos(ang), rb*np.sin(ang)
        ox, oy = 0.20*np.cos(ang), 0.20*np.sin(ang)
        b = len(verts)
        verts += [[cx, cy, 0.0], [cx, cy, 0.22], [cx+ox, cy+oy, 0.0]]
        faces.append([b, b+1, b+2])
    v = np.array(verts, dtype=np.float32)
    v[:, 2] -= (hb + hn) / 2
    return v, np.array(faces, dtype=np.uint32)


def _normalize(v):
    c = (v.max(0) + v.min(0)) / 2
    v = v - c
    s = np.abs(v).max()
    return v / s if s > 0 else v


def _rot(roll_deg, pitch_deg, yaw_deg):
    r, p, y = np.radians(roll_deg), np.radians(pitch_deg), np.radians(yaw_deg)
    Rx = np.array([[1,0,0],[0,np.cos(r),-np.sin(r)],[0,np.sin(r),np.cos(r)]])
    Ry = np.array([[np.cos(p),0,np.sin(p)],[0,1,0],[-np.sin(p),0,np.cos(p)]])
    Rz = np.array([[np.cos(y),-np.sin(y),0],[np.sin(y),np.cos(y),0],[0,0,1]])
    return Rz @ Ry @ Rx


# ---------------------------------------------------------------------------
# Widget
# ---------------------------------------------------------------------------

class Attitude3DWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(240, 240)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)
        self.setStyleSheet("background:#0d1117;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self._glview = gl.GLViewWidget()
        self._glview.setBackgroundColor('#0d1117')
        self._glview.setCameraPosition(distance=3.2, elevation=20, azimuth=40)
        self._glview.setSizePolicy(QSizePolicy.Policy.Expanding,
                                   QSizePolicy.Policy.Expanding)
        lay.addWidget(self._glview)

        # Grid
        grid = gl.GLGridItem()
        grid.setSize(4, 4); grid.setSpacing(0.5, 0.5); grid.translate(0, 0, -1.3)
        self._glview.addItem(grid)

        # Ejes
        for pts, col in [
            ([[0,0,0],[1.3,0,0]], (1.0, 0.2, 0.2, 0.7)),
            ([[0,0,0],[0,1.3,0]], (0.2, 1.0, 0.2, 0.7)),
            ([[0,0,0],[0,0,1.3]], (0.2, 0.4, 1.0, 0.7)),
        ]:
            self._glview.addItem(gl.GLLinePlotItem(
                pos=np.array(pts, dtype=np.float32),
                color=col, width=2, antialias=True))

        # Malla
        self._verts0, self._faces = self._load()
        self._mesh = gl.GLMeshItem(
            vertexes=self._verts0, faces=self._faces,
            smooth=True, color=(0.35, 0.60, 1.0, 1.0),
            drawEdges=True, edgeColor=(0.15, 0.30, 0.6, 0.5),
            glOptions='opaque',
        )
        self._glview.addItem(self._mesh)

    def _load(self):
        try:
            if os.path.isfile(MODEL_PATH):
                ext = os.path.splitext(MODEL_PATH)[1].lower()
                v, f = _load_stl(MODEL_PATH) if ext == '.stl' else _load_obj(MODEL_PATH)
                print(f"[3D] Modelo cargado: {MODEL_PATH} ({len(f)} triángulos)")
                return _normalize(v), f
        except Exception as e:
            print(f"[3D] Error: {e}")
        print("[3D] Modelo procedural")
        v, f = _make_procedural()
        return _normalize(v), f

    def update_attitude(self, roll: float, pitch: float, yaw: float):
        R = _rot(roll, pitch, yaw)
        rotated = (R @ self._verts0.T).T.astype(np.float32)
        self._mesh.setMeshData(vertexes=rotated, faces=self._faces, smooth=True)

"""
SimScale Parametric Sweep GUI
==============================
Interfaz gráfica para automatizar barridos paramétricos en SimScale
sobre velocidad, ángulo de ataque y densidad del aire.

Requisitos:
    pip install PyQt6 matplotlib
    pip install git+https://github.com/SimScaleGmbH/simscale-python-sdk.git

Uso:
    python simscale_sweep_gui.py
"""

import sys, math, time, copy, csv, json, os
from datetime import datetime

from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTabWidget, QDialog,
    QVBoxLayout, QHBoxLayout, QGridLayout, QFormLayout,
    QLabel, QLineEdit, QPushButton, QSpinBox, QDoubleSpinBox,
    QTableWidget, QTableWidgetItem, QHeaderView, QComboBox,
    QGroupBox, QMessageBox, QFileDialog, QSplitter, QTextEdit,
    QScrollArea, QFrame, QSizePolicy
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QSize
from PyQt6.QtGui import QFont, QColor, QPalette, QIcon

try:
    from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
    from matplotlib.figure import Figure
    import matplotlib
    matplotlib.rcParams.update({
        'axes.facecolor': '#1a1d2e', 'figure.facecolor': '#13152a',
        'axes.edgecolor': '#3d4266', 'text.color': '#c8d0f0',
        'axes.labelcolor': '#c8d0f0', 'xtick.color': '#8890b8',
        'ytick.color': '#8890b8', 'grid.color': '#2a2d42',
        'axes.prop_cycle': matplotlib.cycler(color=[
            '#6ee7f7','#a78bfa','#34d399','#f59e0b','#f87171',
            '#60a5fa','#fb7185','#a3e635'
        ])
    })
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

try:
    import simscale_sdk as sim_sdk
    HAS_SDK = True
except ImportError:
    HAS_SDK = False

# ══════════════════════════════════════════════════════════════════
#  ESTILOS
# ══════════════════════════════════════════════════════════════════

DARK = "#13152a"
PANEL = "#1a1d2e"
SURFACE = "#222540"
BORDER = "#3d4266"
ACCENT = "#6ee7f7"
ACCENT2 = "#a78bfa"
TEXT = "#c8d0f0"
TEXT_DIM = "#6870a0"
SUCCESS = "#34d399"
WARNING = "#f59e0b"
ERROR = "#f87171"
RUNNING = "#60a5fa"

QSS = f"""
QWidget {{
    background-color: {DARK};
    color: {TEXT};
    font-family: 'Consolas', 'JetBrains Mono', 'Courier New', monospace;
    font-size: 12px;
}}
QMainWindow, QDialog {{ background-color: {DARK}; }}
QTabWidget::pane {{
    border: 1px solid {BORDER};
    background-color: {PANEL};
    border-radius: 4px;
}}
QTabBar::tab {{
    background: {SURFACE};
    color: {TEXT_DIM};
    padding: 8px 20px;
    border: 1px solid {BORDER};
    border-bottom: none;
    border-top-left-radius: 4px;
    border-top-right-radius: 4px;
    margin-right: 2px;
    font-size: 11px;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QTabBar::tab:selected {{
    background: {PANEL};
    color: {ACCENT};
    border-bottom: 2px solid {ACCENT};
}}
QTabBar::tab:hover:!selected {{ color: {TEXT}; background: #2a2d42; }}
QGroupBox {{
    border: 1px solid {BORDER};
    border-radius: 6px;
    margin-top: 14px;
    padding: 12px 8px 8px 8px;
    font-size: 11px;
    color: {TEXT_DIM};
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    subcontrol-position: top left;
    padding: 0 6px;
    left: 12px;
    color: {ACCENT};
}}
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 5px 8px;
    color: {TEXT};
    selection-background-color: {ACCENT2};
}}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus {{
    border-color: {ACCENT};
}}
QComboBox::drop-down {{ border: none; }}
QComboBox::down-arrow {{ width: 10px; }}
QComboBox QAbstractItemView {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT2};
}}
QPushButton {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 4px;
    padding: 6px 16px;
    color: {TEXT};
    font-size: 11px;
    letter-spacing: 1px;
}}
QPushButton:hover {{ border-color: {ACCENT}; color: {ACCENT}; }}
QPushButton:pressed {{ background: #2a2d42; }}
QPushButton#accent {{
    background: transparent;
    border: 1px solid {ACCENT};
    color: {ACCENT};
}}
QPushButton#accent:hover {{ background: {ACCENT}; color: {DARK}; font-weight: bold; }}
QPushButton#danger {{
    border-color: {ERROR};
    color: {ERROR};
}}
QPushButton#danger:hover {{ background: {ERROR}; color: {DARK}; }}
QPushButton#success {{
    border-color: {SUCCESS};
    color: {SUCCESS};
}}
QPushButton#success:hover {{ background: {SUCCESS}; color: {DARK}; font-weight: bold; }}
QTableWidget {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    gridline-color: {BORDER};
    border-radius: 4px;
    outline: none;
}}
QTableWidget::item {{ padding: 4px 8px; }}
QTableWidget::item:selected {{ background: {ACCENT2}; color: white; }}
QHeaderView::section {{
    background: {PANEL};
    border: none;
    border-right: 1px solid {BORDER};
    border-bottom: 1px solid {BORDER};
    padding: 5px 8px;
    color: {TEXT_DIM};
    font-size: 10px;
    letter-spacing: 1px;
    text-transform: uppercase;
}}
QTextEdit {{
    background: {SURFACE};
    border: 1px solid {BORDER};
    border-radius: 4px;
    color: {TEXT};
    font-family: 'Consolas', monospace;
    font-size: 11px;
}}
QScrollBar:vertical {{
    background: {SURFACE};
    width: 8px;
    border-radius: 4px;
}}
QScrollBar::handle:vertical {{
    background: {BORDER};
    border-radius: 4px;
    min-height: 20px;
}}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
QLabel#header {{
    font-size: 18px;
    color: {ACCENT};
    letter-spacing: 3px;
    font-weight: bold;
}}
QLabel#sub {{
    color: {TEXT_DIM};
    font-size: 10px;
    letter-spacing: 2px;
}}
QFrame#separator {{
    background: {BORDER};
    max-height: 1px;
}}
"""

STATUS_COLORS = {
    'CREATING': WARNING,
    'CREATED':  TEXT_DIM,
    'RUNNING':  RUNNING,
    'FINISHED': SUCCESS,
    'FAILED':   ERROR,
    'CANCELED': ERROR,
    'ERROR':    ERROR,
    'PENDING':  TEXT_DIM,
}

# ══════════════════════════════════════════════════════════════════
#  AXIS & VECTOR HELPERS
# ══════════════════════════════════════════════════════════════════

AXIS_OPTIONS = ["+X", "-X", "+Y", "-Y", "+Z", "-Z"]

def parse_axis(s):
    return s[1].lower(), (1.0 if s[0] == '+' else -1.0)

def compute_lift_drag(forces: dict, aoa_deg: float,
                      flow_axis_str: str, lift_axis_str: str) -> dict:
    """
    Transform body-frame forces to wind-frame Lift and Drag.

    SimScale returns forces in the simulation geometry axes (body frame).
    Lift and Drag are defined relative to the freestream direction:

      Drag = F · flow_unit_vector      (parallel to freestream)
      Lift = F · lift_unit_vector      (perpendicular to freestream, in flow plane)

    The flow and lift unit vectors rotate with AoA:
      flow_hat = cos(AoA)*flow_axis + sin(AoA)*lift_axis
      lift_hat = -sin(AoA)*flow_axis + cos(AoA)*lift_axis
    """
    import math
    rad = math.radians(aoa_deg)

    # Parse which geometric axis is flow and which is lift
    fc, fs = parse_axis(flow_axis_str)   # e.g. z, -1.0
    lc, ls = parse_axis(lift_axis_str)   # e.g. y, +1.0

    # Body-frame force components
    Ff = forces.get(f'f{fc}', 0.0) or 0.0   # force along flow geometric axis
    Fl = forces.get(f'f{lc}', 0.0) or 0.0   # force along lift geometric axis

    # Account for axis sign conventions
    Ff *= fs
    Fl *= ls

    # Rotate to wind frame
    drag =  Ff * math.cos(rad) + Fl * math.sin(rad)
    lift = -Ff * math.sin(rad) + Fl * math.cos(rad)

    return {'lift': round(lift, 6), 'drag': round(drag, 6)}


def compute_velocity_vector(speed, aoa_deg, flow_axis_str, lift_axis_str):
    rad = math.radians(aoa_deg)
    fc, fs = parse_axis(flow_axis_str)
    lc, ls = parse_axis(lift_axis_str)
    v = {'x': 0.0, 'y': 0.0, 'z': 0.0}
    v[fc] = round(fs * speed * math.cos(rad), 6)
    v[lc] = round(ls * speed * math.sin(rad), 6)
    return v

# ══════════════════════════════════════════════════════════════════
#  SIMSCALE SDK HELPERS
# ══════════════════════════════════════════════════════════════════

def get_sdk_client(api_key):
    cfg = sim_sdk.Configuration()
    cfg.host = "https://api.simscale.com/v0"
    cfg.api_key = {"X-API-KEY": api_key}
    return sim_sdk.ApiClient(cfg)

def make_velocity_bc(orig_bc, speed, aoa_deg, flow_axis, lift_axis):
    v = compute_velocity_vector(speed, aoa_deg, flow_axis, lift_axis)
    velocity = sim_sdk.FixedValueVBC(
        value=sim_sdk.DimensionalVectorFunctionSpeed(
            value=sim_sdk.ComponentVectorFunction(
                x=sim_sdk.ConstantFunction(value=v['x']),
                y=sim_sdk.ConstantFunction(value=v['y']),
                z=sim_sdk.ConstantFunction(value=v['z']),
            ),
            unit="m/s",
        )
    )
    return sim_sdk.VelocityInletBC(
        name=orig_bc.name,
        velocity=velocity,
        turbulence=orig_bc.turbulence,
        topological_reference=orig_bc.topological_reference,
    )

def set_material_density(spec, density_val):
    """Find and set density in model materials. Handles list or single object."""
    mats_obj = getattr(spec.model, 'materials', None)
    if mats_obj is None:
        return False
    # Normalize to list
    mats = mats_obj if isinstance(mats_obj, list) else [mats_obj]
    for mat in mats:
        # Try common nesting paths for density
        for attr_path in [('density',), ('material', 'density'), ('fluid', 'density')]:
            obj = mat
            for a in attr_path:
                obj = getattr(obj, a, None)
                if obj is None:
                    break
            if obj is not None and hasattr(obj, 'value'):
                obj.value = density_val
                return True
    return False

def find_inlet_idx(bcs):
    for i, bc in enumerate(bcs):
        t = getattr(bc, 'type', '') or ''
        if isinstance(bc, sim_sdk.VelocityInletBC) or 'VELOCITY_INLET' in t.upper():
            return i
    return -1

def create_sim_variant(sims_api, project_id, base_spec,
                       speed, aoa, density, flow_ax, lift_ax, name, **kwargs):
    ns = copy.deepcopy(base_spec)
    ns.name = name

    # Preserve mesh_id: use override if provided, else from base spec
    override_mesh = kwargs.get('mesh_id_override')
    chosen_mesh   = override_mesh or (base_spec.mesh_id if hasattr(base_spec, 'mesh_id') else None)
    if chosen_mesh:
        ns.mesh_id = chosen_mesh
    if hasattr(base_spec, 'geometry_id') and base_spec.geometry_id:
        ns.geometry_id = base_spec.geometry_id

    bcs = ns.model.boundary_conditions
    idx = find_inlet_idx(bcs)
    if idx == -1:
        raise ValueError("VelocityInletBC no encontrada")
    bcs[idx] = make_velocity_bc(bcs[idx], speed, aoa, flow_ax, lift_ax)
    ns.model.boundary_conditions = bcs
    set_material_density(ns, density)
    r = sims_api.create_simulation(project_id, ns)
    return r.simulation_id

def fetch_force_results(runs_api, project_id, sim_id, run_id):
    """
    Fetch last-iteration force values. Uses get_simulation_run_results
    to find force result items, then downloads their CSV data.
    """
    import urllib.request, csv, io, json as _json

    api_key = runs_api.api_client.configuration.api_key.get("X-API-KEY", "")

    def download_csv(url):
        req = urllib.request.Request(url, headers={"X-API-KEY": api_key})
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode('utf-8')

    def parse_forces_from_csv(raw):
        """
        SimScale force CSVs have a time-series format.
        Columns vary but typically include patterns like:
          'Time (s)', 'Pressure force x (N)', 'Viscous force x (N)',
          'Total force x (N)', 'Total moment x (N·m)', etc.
        We take the LAST row (converged) and sum pressure+viscous if
        total columns are not present.
        """
        reader = list(csv.DictReader(io.StringIO(raw)))
        if not reader:
            return {'error': 'CSV empty'}

        last   = reader[-1]
        cols   = list(last.keys())
        out    = {}

        # Map patterns to output keys — order matters (more specific first)
        # SimScale uses UPPERCASE_WITH_UNDERSCORES: PRESSURE_FORCE_X, VISCOUS_FORCE_X etc.
        patterns = [
            # Exact SimScale column names (uppercase underscore)
            ('total_force_x',    'fx'), ('total_force_y',    'fy'), ('total_force_z',    'fz'),
            ('total_moment_x',   'mx'), ('total_moment_y',   'my'), ('total_moment_z',   'mz'),
            ('pressure_force_x', 'pfx'),('pressure_force_y', 'pfy'),('pressure_force_z', 'pfz'),
            ('viscous_force_x',  'vfx'),('viscous_force_y',  'vfy'),('viscous_force_z',  'vfz'),
            ('pressure_moment_x','pmx'),('pressure_moment_y','pmy'),('pressure_moment_z','pmz'),
            ('viscous_moment_x', 'vmx'),('viscous_moment_y', 'vmy'),('viscous_moment_z', 'vmz'),
            # Fallback: space-separated lowercase
            ('total force x',    'fx'), ('total force y',    'fy'), ('total force z',    'fz'),
            ('total moment x',   'mx'), ('total moment y',   'my'), ('total moment z',   'mz'),
            ('pressure force x', 'pfx'),('pressure force y', 'pfy'),('pressure force z', 'pfz'),
            ('viscous force x',  'vfx'),('viscous force y',  'vfy'),('viscous force z',  'vfz'),
            ('force x',          'fx'), ('force y',          'fy'), ('force z',          'fz'),
            ('moment x',         'mx'), ('moment y',         'my'), ('moment z',         'mz'),
        ]

        raw_vals = {}
        for col, val in last.items():
            # Normalize: lowercase + replace spaces with underscores for matching
            cl = col.lower().strip().replace(' ', '_')
            for pat, key in patterns:
                if pat in cl and key not in raw_vals:
                    try:
                        raw_vals[key] = round(float(val), 6)
                    except:
                        pass

        # If we got pressure+viscous but not total, compute total
        for ax in ['x','y','z']:
            fk = f'f{ax}'
            if fk not in raw_vals:
                pf = raw_vals.get(f'pf{ax}', 0)
                vf = raw_vals.get(f'vf{ax}', 0)
                if pf or vf:
                    raw_vals[fk] = round(pf + vf, 6)

        # Copy only the 6 main keys
        for k in ['fx','fy','fz','mx','my','mz']:
            if k in raw_vals:
                out[k] = raw_vals[k]

        if not out:
            # Return the actual header so user can see column names
            out = {'error': f'Columns not matched. CSV header: {", ".join(cols[:12])}'}

        return out

    try:
        results = runs_api.get_simulation_run_results(project_id, sim_id, run_id)
        items   = getattr(results, 'embedded', []) or []

        # Build debug summary of all result items
        debug_items = []
        for item in items:
            d = item.to_dict() if hasattr(item, 'to_dict') else {}
            debug_items.append(d)

        if not items:
            return {'error': 'No result items returned by API. '
                             'Check Result Control is configured in the base simulation.'}

        # Find force-related items
        force_items = []
        for item in items:
            d    = item.to_dict() if hasattr(item, 'to_dict') else {}
            name = str(d.get('name', '') or d.get('type', '') or '').lower()
            cat  = str(d.get('category', '') or '').lower()
            if 'force' in name or 'force' in cat:
                force_items.append((item, d))

        if not force_items:
            # Return all available items for debugging
            names = [str(i.get('name','?') or i.get('type','?')) for i in debug_items]
            return {'error': f'No force result found among {len(items)} items: {names[:10]}'}

        # Try each force item
        for item, d in force_items:
            # Extract download URL from multiple possible locations
            download_url = None

            # 1. From _links dict
            links = d.get('_links') or d.get('links') or {}
            if isinstance(links, dict):
                dl = links.get('download') or {}
                download_url = dl.get('href') if isinstance(dl, dict) else dl

            # 2. Direct field
            if not download_url:
                download_url = d.get('download') or d.get('download_url')

            # 3. From SDK object attributes
            if not download_url:
                raw_links = getattr(item, '_links', None) or getattr(item, 'links', None)
                if raw_links:
                    dl = getattr(raw_links, 'download', None)
                    if dl:
                        download_url = getattr(dl, 'href', None) or str(dl)

            # --- Debug: print full item dict to find correct URL field ---
            url_candidates = []

            # Walk the entire item dict recursively looking for URLs
            def find_urls(obj, path=""):
                found = []
                if isinstance(obj, str) and (obj.startswith("http") or obj.startswith("/")):
                    found.append((path, obj))
                elif isinstance(obj, dict):
                    for k, v in obj.items():
                        found.extend(find_urls(v, f"{path}.{k}"))
                elif isinstance(obj, list):
                    for i, v in enumerate(obj):
                        found.extend(find_urls(v, f"{path}[{i}]"))
                return found

            url_candidates = find_urls(d)

            if not url_candidates:
                return {'error': f'Force item found but no URLs in item. '
                                 f'Full item: {str(d)[:400]}'}

            # Try each URL candidate
            errors = []
            for path, url in url_candidates:
                try:
                    raw = download_csv(url)
                    forces = parse_forces_from_csv(raw)
                    if forces:
                        return forces
                    header = raw.split("\n")[0] if raw else "(empty)"
                    errors.append(f"URL at '{path}' downloaded but columns not recognized. Header: {header[:150]}")
                except Exception as e:
                    errors.append(f"URL at '{path}' = {url[:80]} → {e}")

            return {'error': " | ".join(errors[:3])}

    except Exception as e:
        return {'error': f'API call failed: {str(e)[:300]}'}

# ══════════════════════════════════════════════════════════════════
#  SWEEP WORKER THREAD
# ══════════════════════════════════════════════════════════════════

class SweepWorker(QThread):
    log_msg     = pyqtSignal(str)
    sim_update  = pyqtSignal(dict)   # row update
    run_done    = pyqtSignal(dict)   # result ready
    all_done    = pyqtSignal()

    def __init__(self, cfg):
        super().__init__()
        self.cfg = cfg
        self._stop = False

    def stop(self):
        self._stop = True

    def run(self):
        try:
            self._sweep()
        except Exception as e:
            import traceback
            self.log_msg.emit(f"❌ Error fatal: {e}")
            self.log_msg.emit(traceback.format_exc()[:800])
        finally:
            self.all_done.emit()

    def _sweep(self):
        c = self.cfg
        with get_sdk_client(c['api_key']) as client:
            sapi = sim_sdk.SimulationsApi(client)
            rapi = sim_sdk.SimulationRunsApi(client)

            self.log_msg.emit("► Obteniendo spec base...")
            base = sapi.get_simulation(c['project_id'], c['sim_id'])
            self.log_msg.emit(f"  ✔ version={base.version}\n")

            for density in c['densities']:
                if self._stop: break
                for vel_cfg in c['velocity_configs']:
                    if self._stop: break
                    speed = vel_cfg['speed']
                    aoa_list = vel_cfg['aoa_values']
                    n_par = c['n_parallel']

                    self.log_msg.emit(f"{'─'*52}")
                    self.log_msg.emit(f"▶ V={speed} m/s  ρ={density} kg/m³  ({len(aoa_list)} AoA)")

                    # Create all sims for group
                    group = []
                    for aoa in aoa_list:
                        if self._stop: break
                        name = f"V{speed:.1f}_AoA{aoa:+.2f}_D{density:.4f}"
                        key  = name
                        row  = dict(key=key, speed=speed, aoa=aoa,
                                    density=density, sim_id=None,
                                    run_id=None, status='CREATING')
                        self.sim_update.emit(row)
                        try:
                            mesh_override = c.get('mesh_id') or None
                            sid = create_sim_variant(
                                sapi, c['project_id'], base,
                                speed, aoa, density,
                                c['flow_axis'], c['lift_axis'], name,
                                mesh_id_override=mesh_override
                            )
                        except sim_sdk.ApiException as _merr:
                            _body = getattr(_merr, 'body', '') or ''
                            if 'meshId' in str(_body) and mesh_override:
                                self.log_msg.emit("  ⚠ meshId rechazado, retry sin override...")
                                sid = create_sim_variant(
                                    sapi, c['project_id'], base,
                                    speed, aoa, density,
                                    c['flow_axis'], c['lift_axis'], name,
                                    mesh_id_override=None
                                )
                            else:
                                raise
                        except Exception as e:
                            row.update(status='ERROR')
                            self.sim_update.emit(dict(row))
                            self.log_msg.emit(f"  ❌ {name}: {e}")
                            continue

                        # --- Success: sid is set ---
                        row.update(sim_id=sid, status='CREATED')
                        self.sim_update.emit(dict(row))
                        group.append(dict(row))
                        self.log_msg.emit(f"  ✔ Creada: {name}")

                        # Assign mesh via update_simulation
                        mesh_id_to_assign = c.get('mesh_id')
                        if mesh_id_to_assign:
                            try:
                                created_spec = sapi.get_simulation(c['project_id'], sid)
                                created_spec.mesh_id = mesh_id_to_assign
                                sapi.update_simulation(c['project_id'], sid, created_spec)
                                self.log_msg.emit(f"  ✔ Malla asignada → {mesh_id_to_assign[:8]}...")
                            except Exception as me:
                                self.log_msg.emit(f"  ⚠ No se pudo asignar malla: {me}")
                        time.sleep(1.2)

                    # Launch in batches
                    for i in range(0, len(group), n_par):
                        if self._stop: break
                        batch = group[i:i+n_par]

                        for entry in batch:
                            if self._stop or not entry.get('sim_id'): continue
                            try:
                                run_obj = sim_sdk.SimulationRun(name=f"Run_{entry['key']}")
                                cr = rapi.create_simulation_run(
                                    c['project_id'], entry['sim_id'], run_obj)
                                rid = cr.run_id
                                rapi.start_simulation_run(
                                    c['project_id'], entry['sim_id'], rid)
                                entry['run_id'] = rid
                                entry['status'] = 'RUNNING'
                                self.sim_update.emit(dict(entry))
                                self.log_msg.emit(f"  🚀 {entry['key']}")
                                time.sleep(1.5)
                            except Exception as e:
                                entry['status'] = 'ERROR'
                                self.sim_update.emit(dict(entry))
                                self.log_msg.emit(f"  ❌ launch {entry['key']}: {e}")

                        # Poll until batch done
                        active = [e for e in batch if e.get('run_id')]
                        while active and not self._stop:
                            pending = []
                            for e in active:
                                try:
                                    s = rapi.get_simulation_run(
                                        c['project_id'], e['sim_id'], e['run_id']
                                    ).status
                                    if s in ('FINISHED','FAILED','CANCELED'):
                                        e['status'] = s
                                        self.sim_update.emit(dict(e))
                                        self.log_msg.emit(
                                            f"  {'✅' if s=='FINISHED' else '❌'} {e['key']}: {s}")
                                        if s == 'FINISHED':
                                            try:
                                                forces = fetch_force_results(
                                                    rapi, c['project_id'],
                                                    e['sim_id'], e['run_id'])
                                            except Exception as fe:
                                                forces = {'error': str(fe)[:200]}
                                            # Compute Lift/Drag in worker thread
                                            # where we have aoa and axes available
                                            if isinstance(forces, dict) and 'error' not in forces:
                                                try:
                                                    ld = compute_lift_drag(
                                                        forces,
                                                        float(e.get('aoa', 0)),
                                                        c.get('flow_axis', '-Z'),
                                                        c.get('lift_axis', '+Y')
                                                    )
                                                    forces.update(ld)
                                                    self.log_msg.emit(
                                                        f"  📊 Lift={ld['lift']:.4f} N  "
                                                        f"Drag={ld['drag']:.4f} N")
                                                except Exception as lde:
                                                    self.log_msg.emit(f"  ⚠ L/D error: {lde}")
                                            try:
                                                self.run_done.emit({
                                                    **e, 'forces': forces
                                                })
                                            except Exception as re:
                                                self.log_msg.emit(f"  ⚠ emit error: {re}")
                                    else:
                                        pending.append(e)
                                except:
                                    pending.append(e)
                            active = pending
                            if active:
                                time.sleep(30)

        self.log_msg.emit("\n✅ Sweep completado")

# ══════════════════════════════════════════════════════════════════
#  CONNECTION TAB
# ══════════════════════════════════════════════════════════════════

class ConnectionTab(QWidget):
    tested = pyqtSignal(bool, str)  # success, message

    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(30, 20, 30, 20)
        root.setSpacing(16)

        # Header
        hdr = QLabel("SIMSCALE CONNECTION")
        hdr.setObjectName("header")
        root.addWidget(hdr)
        sub = QLabel("API KEY · PROJECT · SIMULATION")
        sub.setObjectName("sub")
        root.addWidget(sub)
        sep = QFrame(); sep.setObjectName("separator"); sep.setFixedHeight(1)
        root.addWidget(sep)
        root.addSpacing(8)

        grp = QGroupBox("CREDENTIALS")
        form = QFormLayout(grp)
        form.setSpacing(10)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)

        self.api_key = QLineEdit(); self.api_key.setPlaceholderText("xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx")
        self.api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.project_id = QLineEdit(); self.project_id.setPlaceholderText("61850572691105193")
        self.sim_id     = QLineEdit(); self.sim_id.setPlaceholderText("8706d602-xxxx-...")

        form.addRow("API Key:", self.api_key)
        form.addRow("Project ID:", self.project_id)
        form.addRow("Simulation ID:", self.sim_id)
        root.addWidget(grp)

        # Buttons
        btn_row = QHBoxLayout()
        self.btn_test = QPushButton("TEST CONNECTION"); self.btn_test.setObjectName("accent")
        self.btn_save = QPushButton("SAVE CONFIG")
        self.btn_load = QPushButton("LOAD CONFIG")
        btn_row.addWidget(self.btn_test)
        btn_row.addWidget(self.btn_save)
        btn_row.addWidget(self.btn_load)
        root.addLayout(btn_row)

        # Status
        self.status_lbl = QLabel("")
        self.status_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        root.addWidget(self.status_lbl)

        # Sim info display
        self.info_box = QTextEdit()
        self.info_box.setReadOnly(True)
        self.info_box.setMaximumHeight(180)
        self.info_box.setPlaceholderText("Simulation info will appear here after test...")
        root.addWidget(self.info_box)
        root.addStretch()

        # Connect
        self.btn_test.clicked.connect(self._test)
        self.btn_save.clicked.connect(self._save)
        self.btn_load.clicked.connect(self._load)

    def _test(self):
        if not HAS_SDK:
            self.status_lbl.setText("❌  simscale-sdk not installed")
            return
        self.status_lbl.setText("Testing...")
        self.btn_test.setEnabled(False)
        self._tester = TestWorker(self.api_key.text().strip(),
                                  self.project_id.text().strip(),
                                  self.sim_id.text().strip())
        self._tester.done.connect(self._on_test_done)
        self._tester.start()

    def _on_test_done(self, ok, msg, info):
        self.btn_test.setEnabled(True)
        if ok:
            self.status_lbl.setStyleSheet(f"color: {SUCCESS}")
            self.status_lbl.setText("✅  Connection successful")
        else:
            self.status_lbl.setStyleSheet(f"color: {ERROR}")
            self.status_lbl.setText(f"❌  {msg}")
        self.info_box.setText(info)
        self.tested.emit(ok, msg)

    def _save(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save Config", "simscale_config.json", "JSON (*.json)")
        if path:
            with open(path, 'w') as f:
                json.dump({'api_key':    self.api_key.text(),
                           'project_id': self.project_id.text(),
                           'sim_id':     self.sim_id.text()}, f, indent=2)

    def _load(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Config", "", "JSON (*.json)")
        if path:
            with open(path) as f:
                d = json.load(f)
            self.api_key.setText(d.get('api_key',''))
            self.project_id.setText(d.get('project_id',''))
            self.sim_id.setText(d.get('sim_id',''))

    def get_credentials(self):
        return (self.api_key.text().strip(),
                self.project_id.text().strip(),
                self.sim_id.text().strip())


class TestWorker(QThread):
    done = pyqtSignal(bool, str, str)
    def __init__(self, api_key, project_id, sim_id):
        super().__init__()
        self.api_key = api_key
        self.project_id = project_id
        self.sim_id = sim_id
    def run(self):
        try:
            with get_sdk_client(self.api_key) as client:
                sapi = sim_sdk.SimulationsApi(client)
                s = sapi.get_simulation(self.project_id, self.sim_id)
                bcs = s.model.boundary_conditions
                mats_obj = getattr(s.model, 'materials', None)
                # materials can be a single object or list depending on solver type
                if isinstance(mats_obj, list):
                    mats = mats_obj
                elif mats_obj is not None:
                    mats = [mats_obj]
                else:
                    mats = []

                mid = getattr(s, 'mesh_id', None) or '(no asignada)'
                info = f"Name:     {s.name}\nVersion:  {s.version}\nMesh ID:  {mid}\n\n"
                info += f"Boundary Conditions ({len(bcs)}):\n"
                for bc in bcs:
                    info += f"  • {type(bc).__name__} — '{getattr(bc,'name','?')}'\n"
                info += f"\nMaterials ({len(mats)}):\n"
                for m in mats:
                    info += f"  • {type(m).__name__} — '{getattr(m,'name','?')}'\n"
                    # density may live at different nesting levels
                    for attr_path in [('density',), ('material','density'), ('fluid','density')]:
                        obj = m
                        for a in attr_path:
                            obj = getattr(obj, a, None)
                            if obj is None: break
                        if obj and hasattr(obj, 'value'):
                            info += f"    density = {obj.value} {getattr(obj,'unit','')}\n"
                            break
                self.done.emit(True, "OK", info)
        except Exception as e:
            self.done.emit(False, str(e)[:200], "")

# ══════════════════════════════════════════════════════════════════
#  CONFIG TAB
# ══════════════════════════════════════════════════════════════════

class ConfigTab(QWidget):
    def __init__(self):
        super().__init__()
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 16, 20, 16)
        root.setSpacing(12)

        split = QSplitter(Qt.Orientation.Horizontal)

        # ── Left: Axes + Densities ──────────────────
        left = QWidget()
        lv = QVBoxLayout(left)
        lv.setContentsMargins(0,0,8,0)
        lv.setSpacing(12)

        # Axes
        ax_grp = QGroupBox("AXIS ORIENTATION")
        ax_form = QFormLayout(ax_grp)
        ax_form.setSpacing(8)
        self.flow_axis = QComboBox(); self.flow_axis.addItems(AXIS_OPTIONS)
        self.flow_axis.setCurrentText("-Z")
        self.lift_axis = QComboBox(); self.lift_axis.addItems(AXIS_OPTIONS)
        self.lift_axis.setCurrentText("+Y")
        self.span_lbl = QLabel("+X  (calculated)")
        self.span_lbl.setStyleSheet(f"color: {TEXT_DIM}")
        ax_form.addRow("Flow direction:", self.flow_axis)
        ax_form.addRow("Lift direction:", self.lift_axis)
        ax_form.addRow("Span (info):", self.span_lbl)
        lv.addWidget(ax_grp)

        self.flow_axis.currentTextChanged.connect(self._update_span)
        self.lift_axis.currentTextChanged.connect(self._update_span)
        self._update_span()

        # Densities
        den_grp = QGroupBox("DENSITIES (kg/m³)")
        dv = QVBoxLayout(den_grp)
        self.den_table = QTableWidget(0, 1)
        self.den_table.setHorizontalHeaderLabels(["ρ (kg/m³)"])
        self.den_table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch)
        self.den_table.setMaximumHeight(180)
        dv.addWidget(self.den_table)
        den_btns = QHBoxLayout()
        b_add_d = QPushButton("+ ADD"); b_add_d.setObjectName("accent")
        b_rem_d = QPushButton("- REMOVE"); b_rem_d.setObjectName("danger")
        den_btns.addWidget(b_add_d); den_btns.addWidget(b_rem_d)
        dv.addLayout(den_btns)
        lv.addWidget(den_grp)
        b_add_d.clicked.connect(self._add_density)
        b_rem_d.clicked.connect(self._remove_density)
        self._add_density_val(1.225)

        # Range generators
        gen_grp = QGroupBox("QUICK RANGE GENERATOR")
        gv = QGridLayout(gen_grp)
        gv.addWidget(QLabel("Start:"), 0, 0)
        self.den_start = QDoubleSpinBox(); self.den_start.setRange(0.01,10); self.den_start.setValue(0.5)
        gv.addWidget(self.den_start, 0, 1)
        gv.addWidget(QLabel("End:"), 0, 2)
        self.den_end = QDoubleSpinBox(); self.den_end.setRange(0.01,10); self.den_end.setValue(1.225)
        gv.addWidget(self.den_end, 0, 3)
        gv.addWidget(QLabel("Steps:"), 1, 0)
        self.den_steps = QSpinBox(); self.den_steps.setRange(2,50); self.den_steps.setValue(3)
        gv.addWidget(self.den_steps, 1, 1)
        b_gen_d = QPushButton("GENERATE"); b_gen_d.clicked.connect(self._gen_densities)
        gv.addWidget(b_gen_d, 1, 2, 1, 2)
        lv.addWidget(gen_grp)
        lv.addStretch()

        split.addWidget(left)

        # ── Right: Velocity / AoA table ─────────────
        right = QWidget()
        rv = QVBoxLayout(right)
        rv.setContentsMargins(8,0,0,0)
        rv.setSpacing(8)

        rv.addWidget(QLabel("VELOCITIES & AoA RANGES PER VELOCITY").setObjectName if False else
                     self._make_label("VELOCITIES & AoA RANGES PER VELOCITY", accent=True))

        self.vel_table = QTableWidget(0, 5)
        self.vel_table.setHorizontalHeaderLabels([
            "V (m/s)", "AoA Min (°)", "AoA Max (°)", "Steps", "Preview"
        ])
        hh = self.vel_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed); self.vel_table.setColumnWidth(0, 80)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Fixed); self.vel_table.setColumnWidth(1, 90)
        hh.setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed); self.vel_table.setColumnWidth(2, 90)
        hh.setSectionResizeMode(3, QHeaderView.ResizeMode.Fixed); self.vel_table.setColumnWidth(3, 70)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        self.vel_table.setMinimumHeight(200)
        rv.addWidget(self.vel_table)

        vel_btns = QHBoxLayout()
        b_add_v = QPushButton("+ ADD VELOCITY"); b_add_v.setObjectName("accent")
        b_rem_v = QPushButton("- REMOVE"); b_rem_v.setObjectName("danger")
        b_update_p = QPushButton("REFRESH PREVIEW")
        vel_btns.addWidget(b_add_v); vel_btns.addWidget(b_rem_v); vel_btns.addWidget(b_update_p)
        rv.addLayout(vel_btns)
        b_add_v.clicked.connect(self._add_velocity)
        b_rem_v.clicked.connect(self._remove_velocity)
        b_update_p.clicked.connect(self._update_previews)

        # Quick velocity range
        vgen_grp = QGroupBox("QUICK VELOCITY RANGE")
        vgg = QGridLayout(vgen_grp)
        vgg.addWidget(QLabel("Start (m/s):"), 0, 0)
        self.vel_start = QDoubleSpinBox(); self.vel_start.setRange(0.1,1000); self.vel_start.setValue(10)
        vgg.addWidget(self.vel_start, 0, 1)
        vgg.addWidget(QLabel("End (m/s):"), 0, 2)
        self.vel_end = QDoubleSpinBox(); self.vel_end.setRange(0.1,1000); self.vel_end.setValue(50)
        vgg.addWidget(self.vel_end, 0, 3)
        vgg.addWidget(QLabel("Velocity Steps:"), 1, 0)
        self.vel_steps = QSpinBox(); self.vel_steps.setRange(1,50); self.vel_steps.setValue(3)
        vgg.addWidget(self.vel_steps, 1, 1)
        vgg.addWidget(QLabel("AoA Steps/Vel:"), 1, 2)
        self.aoa_steps_def = QSpinBox(); self.aoa_steps_def.setRange(2,100); self.aoa_steps_def.setValue(5)
        vgg.addWidget(self.aoa_steps_def, 1, 3)
        vgg.addWidget(QLabel("AoA @ V_start (max °):"), 2, 0, 1, 2)
        self.aoa_at_vstart = QDoubleSpinBox(); self.aoa_at_vstart.setRange(0,90); self.aoa_at_vstart.setValue(45)
        vgg.addWidget(self.aoa_at_vstart, 2, 2)
        vgg.addWidget(QLabel("AoA @ V_end (max °):"), 3, 0, 1, 2)
        self.aoa_at_vend = QDoubleSpinBox(); self.aoa_at_vend.setRange(0,90); self.aoa_at_vend.setValue(5)
        vgg.addWidget(self.aoa_at_vend, 3, 2)
        b_gen_v = QPushButton("GENERATE VELOCITY TABLE")
        b_gen_v.setObjectName("success"); b_gen_v.clicked.connect(self._gen_velocities)
        vgg.addWidget(b_gen_v, 4, 0, 1, 4)
        rv.addWidget(vgen_grp)

        # Total count
        self.total_lbl = QLabel("Total simulations: 0")
        self.total_lbl.setStyleSheet(f"color: {ACCENT}; font-size: 13px;")
        rv.addWidget(self.total_lbl)
        rv.addStretch()

        split.addWidget(right)
        split.setSizes([340, 560])
        root.addWidget(split)

        self.vel_table.cellChanged.connect(self._update_previews)
        self._add_velocity_row(30, 0, 10, 5)
        self._update_previews()

    def _make_label(self, text, accent=False):
        l = QLabel(text)
        if accent:
            l.setStyleSheet(f"color: {ACCENT}; font-size: 11px; letter-spacing: 2px;")
        return l

    def _update_span(self):
        axes = {'+X','-X','+Y','-Y','+Z','-Z'}
        used = {self.flow_axis.currentText(), self.lift_axis.currentText()}
        remaining = [a for a in AXIS_OPTIONS if a[1] not in [u[1] for u in used]]
        self.span_lbl.setText(f"{remaining[0] if remaining else '?'}  (span)")

    def _add_density_val(self, val):
        r = self.den_table.rowCount()
        self.den_table.insertRow(r)
        self.den_table.setItem(r, 0, QTableWidgetItem(str(val)))

    def _add_density(self):
        self._add_density_val(1.225)

    def _remove_density(self):
        rows = sorted({i.row() for i in self.den_table.selectedItems()}, reverse=True)
        for r in rows:
            self.den_table.removeRow(r)
        if not rows:
            self.den_table.removeRow(self.den_table.rowCount()-1)

    def _gen_densities(self):
        s, e, n = self.den_start.value(), self.den_end.value(), self.den_steps.value()
        self.den_table.setRowCount(0)
        for v in [s + (e-s)*i/(n-1) for i in range(n)]:
            self._add_density_val(round(v, 4))

    def _add_velocity_row(self, speed=30, aoa_min=0, aoa_max=10, steps=5):
        self.vel_table.blockSignals(True)
        r = self.vel_table.rowCount()
        self.vel_table.insertRow(r)
        self.vel_table.setItem(r, 0, QTableWidgetItem(str(speed)))
        self.vel_table.setItem(r, 1, QTableWidgetItem(str(aoa_min)))
        self.vel_table.setItem(r, 2, QTableWidgetItem(str(aoa_max)))
        self.vel_table.setItem(r, 3, QTableWidgetItem(str(steps)))
        self.vel_table.setItem(r, 4, QTableWidgetItem(""))
        self.vel_table.blockSignals(False)
        self._update_previews()

    def _add_velocity(self):
        self._add_velocity_row(30, 0, 10, 5)

    def _remove_velocity(self):
        rows = sorted({i.row() for i in self.vel_table.selectedItems()}, reverse=True)
        for r in rows:
            self.vel_table.removeRow(r)
        if not rows:
            self.vel_table.removeRow(self.vel_table.rowCount()-1)
        self._update_previews()

    def _update_previews(self):
        self.vel_table.blockSignals(True)
        total = 0
        for r in range(self.vel_table.rowCount()):
            try:
                aoa_min = float(self.vel_table.item(r,1).text())
                aoa_max = float(self.vel_table.item(r,2).text())
                steps   = int(self.vel_table.item(r,3).text())
                aoas = [round(aoa_min + (aoa_max-aoa_min)*i/(steps-1), 2)
                        for i in range(steps)] if steps > 1 else [aoa_min]
                preview = f"{aoas[0]}° … {aoas[-1]}°  ({len(aoas)} pts)"
                self.vel_table.setItem(r, 4, QTableWidgetItem(preview))
                total += len(aoas)
            except:
                self.vel_table.setItem(r, 4, QTableWidgetItem("—"))
        dens = self.den_table.rowCount()
        self.total_lbl.setText(
            f"Total simulations: {total * dens}  "
            f"({total} AoA pts × {dens} densities)")
        self.vel_table.blockSignals(False)

    def _gen_velocities(self):
        vs, ve, vn = (self.vel_start.value(), self.vel_end.value(), self.vel_steps.value())
        aoa_s, aoa_e = self.aoa_at_vstart.value(), self.aoa_at_vend.value()
        steps = self.aoa_steps_def.value()
        self.vel_table.setRowCount(0)
        speeds = [vs + (ve-vs)*i/(vn-1) for i in range(vn)] if vn > 1 else [vs]
        for i, sp in enumerate(speeds):
            t = i/(vn-1) if vn > 1 else 0
            aoa_max_here = round(aoa_s + (aoa_e - aoa_s)*t, 2)
            self._add_velocity_row(round(sp, 2), 0, aoa_max_here, steps)

    def get_velocity_configs(self):
        cfgs = []
        for r in range(self.vel_table.rowCount()):
            try:
                speed   = float(self.vel_table.item(r,0).text())
                aoa_min = float(self.vel_table.item(r,1).text())
                aoa_max = float(self.vel_table.item(r,2).text())
                steps   = max(1, int(self.vel_table.item(r,3).text()))
                aoas = [round(aoa_min + (aoa_max-aoa_min)*i/(steps-1), 4)
                        for i in range(steps)] if steps > 1 else [aoa_min]
                cfgs.append({'speed': speed, 'aoa_values': aoas})
            except:
                pass
        return cfgs

    def get_densities(self):
        ds = []
        for r in range(self.den_table.rowCount()):
            try:
                ds.append(float(self.den_table.item(r,0).text()))
            except:
                pass
        return ds

    def get_axes(self):
        return self.flow_axis.currentText(), self.lift_axis.currentText()

# ══════════════════════════════════════════════════════════════════
#  EXECUTION TAB
# ══════════════════════════════════════════════════════════════════

class ExecutionTab(QWidget):
    def __init__(self):
        super().__init__()
        self.worker = None
        self._rows = {}
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16,12,16,12)
        root.setSpacing(10)

        # Top controls
        ctrl = QHBoxLayout()
        self.n_par_spin = QSpinBox(); self.n_par_spin.setRange(1,20)
        self.n_par_spin.setValue(3); self.n_par_spin.setPrefix("N parallel: ")
        self.n_par_spin.setFixedWidth(160)
        self.btn_start = QPushButton("▶  START SWEEP"); self.btn_start.setObjectName("success")
        self.btn_stop  = QPushButton("■  STOP");        self.btn_stop.setObjectName("danger")
        self.btn_stop.setEnabled(False)
        ctrl.addWidget(self.n_par_spin)
        ctrl.addStretch()
        ctrl.addWidget(self.btn_start)
        ctrl.addWidget(self.btn_stop)
        root.addLayout(ctrl)

        split = QSplitter(Qt.Orientation.Vertical)

        # Status table
        self.status_table = QTableWidget(0, 7)
        self.status_table.setHorizontalHeaderLabels([
            "Simulation", "V (m/s)", "AoA (°)", "ρ (kg/m³)",
            "Status", "Sim ID", "Run ID"
        ])
        hh = self.status_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1,7):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.status_table.setMinimumHeight(200)
        split.addWidget(self.status_table)

        # Log
        self.log = QTextEdit(); self.log.setReadOnly(True)
        self.log.setMinimumHeight(100)
        split.addWidget(self.log)
        split.setSizes([300, 150])
        root.addWidget(split)

        self.btn_start.clicked.connect(lambda: self.on_start_requested())
        self.btn_stop.clicked.connect(self._stop)

    def set_callbacks(self, on_start):
        self._start_cb = on_start

    def on_start_requested(self):
        if hasattr(self, '_start_cb'):
            self._start_cb()

    def set_n_parallel(self):
        return self.n_par_spin.value()

    def start_worker(self, cfg):
        self.status_table.setRowCount(0)
        self._rows.clear()
        self.log.clear()
        self.btn_start.setEnabled(False)
        self.btn_stop.setEnabled(True)
        self.worker = SweepWorker(cfg)
        self.worker.log_msg.connect(self._on_log)
        self.worker.sim_update.connect(self._on_sim_update)
        self.worker.all_done.connect(self._on_done)
        self.worker.start()

    def _stop(self):
        if self.worker:
            self.worker.stop()
            self._on_log("⚠ Stop requested...")

    def _on_log(self, msg):
        self.log.append(msg)
        sb = self.log.verticalScrollBar()
        sb.setValue(sb.maximum())

    def _on_sim_update(self, d):
        key = d['key']
        if key not in self._rows:
            r = self.status_table.rowCount()
            self.status_table.insertRow(r)
            self._rows[key] = r
            self.status_table.setItem(r, 0, QTableWidgetItem(key))
            self.status_table.setItem(r, 1, QTableWidgetItem(str(d['speed'])))
            self.status_table.setItem(r, 2, QTableWidgetItem(str(d['aoa'])))
            self.status_table.setItem(r, 3, QTableWidgetItem(str(d['density'])))
            for c in range(4,7):
                self.status_table.setItem(r, c, QTableWidgetItem(""))

        r = self._rows[key]
        status = d['status']
        item = QTableWidgetItem(status)
        item.setForeground(QColor(STATUS_COLORS.get(status, TEXT)))
        self.status_table.setItem(r, 4, item)
        if d.get('sim_id'):
            self.status_table.setItem(r, 5, QTableWidgetItem(str(d['sim_id'])[:8]+'…'))
        if d.get('run_id'):
            self.status_table.setItem(r, 6, QTableWidgetItem(str(d['run_id'])[:8]+'…'))

    def _on_done(self):
        self.btn_start.setEnabled(True)
        self.btn_stop.setEnabled(False)
        self._on_log("═"*52)
        self._on_log("SWEEP FINISHED")

# ══════════════════════════════════════════════════════════════════
#  RESULTS TAB
# ══════════════════════════════════════════════════════════════════

class ResultsTab(QWidget):
    def __init__(self):
        super().__init__()
        self._results = []
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16,12,16,12)
        root.setSpacing(10)

        # Toolbar
        tb = QHBoxLayout()
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(f"color:{ACCENT}; font-size:10px;")
        self.btn_csv = QPushButton("EXPORT CSV"); self.btn_csv.setObjectName("accent")
        self.btn_refetch = QPushButton("↺ FETCH RESULTS"); self.btn_refetch.setObjectName("success")
        self.plot_x  = QComboBox(); self.plot_x.addItems(["AoA (°)","V (m/s)","ρ (kg/m³)"])
        self.plot_y  = QComboBox(); self.plot_y.addItems(["LIFT","DRAG","Fy","Fx","Fz","My","Mx","Mz"])
        self.btn_plot = QPushButton("REFRESH PLOT")
        tb.addWidget(QLabel("X:")); tb.addWidget(self.plot_x)
        tb.addWidget(QLabel("Y:")); tb.addWidget(self.plot_y)
        tb.addWidget(self.btn_plot)
        self.btn_save_session = QPushButton("SAVE SESSION")
        self.btn_load_session = QPushButton("LOAD SESSION")
        tb.addStretch()
        tb.addWidget(self.status_lbl)
        tb.addWidget(self.btn_load_session)
        tb.addWidget(self.btn_save_session)
        tb.addWidget(self.btn_refetch)
        tb.addWidget(self.btn_csv)
        root.addLayout(tb)

        split = QSplitter(Qt.Orientation.Horizontal)

        # Table
        self.table = QTableWidget(0, 11)
        self.table.setHorizontalHeaderLabels([
            "Simulation", "V (m/s)", "AoA (°)", "ρ (kg/m³)",
            "Fx", "Fy", "Fz", "Mx", "My", "LIFT", "DRAG"
        ])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        for c in range(1, 11):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.table.setMinimumWidth(400)
        split.addWidget(self.table)

        # Plot
        if HAS_MPL:
            self.fig = Figure(figsize=(5,4), tight_layout=True)
            self.canvas = FigureCanvas(self.fig)
            split.addWidget(self.canvas)
        else:
            split.addWidget(QLabel("Install matplotlib for plots"))

        split.setSizes([380, 650])
        root.addWidget(split)

        self.btn_csv.clicked.connect(self._export_csv)
        self.btn_plot.clicked.connect(self._refresh_plot)
        self.btn_refetch.clicked.connect(self._refetch_all)
        self.btn_save_session.clicked.connect(self._save_session)
        self.btn_load_session.clicked.connect(self._load_session)
        self._api_cfg = None  # set by MainWindow after sweep

    def add_result(self, d):
        try:
            self._add_result_safe(d)
        except Exception as e:
            import traceback
            tb = traceback.format_exc()

    def _add_result_safe(self, d):
        self._results.append(d)
        r = self.table.rowCount()
        self.table.insertRow(r)
        forces = d.get('forces', {})

        # Lift/Drag already computed in worker thread if forces are valid.
        # Recompute here only if missing (e.g. loaded from old session).
        if isinstance(forces, dict) and 'error' not in forces and                 'lift' not in forces and                 (forces.get('fx') is not None or forces.get('fy') is not None):
            try:
                aoa_deg = float(d.get('aoa', 0))
                flow_axis, lift_axis = self._get_axes()
                ld = compute_lift_drag(forces, aoa_deg, flow_axis, lift_axis)
                forces.update(ld)
            except Exception as ld_err:
                forces['lift_err'] = str(ld_err)

        # Columns: 0=Name, 1=V, 2=AoA, 3=ρ, 4=Fx, 5=Fy, 6=Fz, 7=Mx, 8=My, 9=LIFT, 10=DRAG
        vals = [d.get('key',''), d.get('speed',''), d.get('aoa',''), d.get('density','')]
        for c, v in enumerate(vals):
            self.table.setItem(r, c, QTableWidgetItem(str(v)))
        for ci, fk in enumerate(['fx','fy','fz','mx','my'], start=4):
            v = forces.get(fk, '—')
            item = QTableWidgetItem(str(round(v,4)) if isinstance(v,float) else str(v))
            if isinstance(v, float):
                item.setForeground(QColor(SUCCESS))
            self.table.setItem(r, ci, item)
        self._refresh_plot()
        # Auto-save session after every result
        try:
            session_path = "simscale_session_autosave.json"
            with open(session_path, 'w') as f:
                json.dump(self._results, f, indent=2, default=str)
        except:
            pass

    def _refresh_plot(self):
        if not HAS_MPL or not self._results:
            return
        self.fig.clear()
        ax = self.fig.add_subplot(111)
        x_key_map = {"AoA (°)": 'aoa', "V (m/s)": 'speed', "ρ (kg/m³)": 'density'}
        y_key_map = {"LIFT":'lift',"DRAG":'drag',
                     "Fy":'fy',"Fx":'fx',"Fz":'fz',"My":'my',"Mx":'mx',"Mz":'mz'}
        xk = x_key_map.get(self.plot_x.currentText(), 'aoa')
        yk = y_key_map.get(self.plot_y.currentText(), 'fy')

        from itertools import groupby
        # Group by (speed, density) combos for multi-line plots
        def group_key(r):
            if xk == 'aoa':
                return (r.get('speed','?'), r.get('density','?'))
            elif xk == 'speed':
                return (r.get('aoa','?'), r.get('density','?'))
            else:
                return (r.get('speed','?'), r.get('aoa','?'))

        grouped = {}
        for r in self._results:
            k = group_key(r)
            grouped.setdefault(k, []).append(r)

        for gk, rows in sorted(grouped.items()):
            rows_sorted = sorted(rows, key=lambda r: float(r.get(xk, 0) or 0))
            xs, ys = [], []
            for row in rows_sorted:
                try:
                    fo = row.get('forces', {})
                    y_val = fo.get(yk) if isinstance(fo, dict) else None
                    if y_val is None or not isinstance(y_val, (int, float)):
                        continue
                    xs.append(float(row.get(xk, 0)))
                    ys.append(float(y_val))
                except:
                    pass
            if xs:
                lbl = f"V={gk[0]} ρ={gk[1]}" if xk=='aoa' else str(gk)
                ax.plot(xs, ys, 'o-', label=lbl, linewidth=1.8, markersize=4)

        ax.set_xlabel(self.plot_x.currentText())
        ax.set_ylabel(self.plot_y.currentText())
        ax.set_title(f"{self.plot_y.currentText()} vs {self.plot_x.currentText()}")
        ax.legend(fontsize=7, loc='best')
        ax.grid(True, alpha=0.4)
        self.canvas.draw()

    def set_api_config(self, api_key, project_id):
        """Store API credentials for re-fetching results."""
        self._api_cfg = {'api_key': api_key, 'project_id': project_id}

    def _get_axes(self):
        """Get flow and lift axis from config tab via parent window."""
        try:
            parent = self.parent()
            while parent:
                if hasattr(parent, 'cfg_tab'):
                    return parent.cfg_tab.get_axes()
                parent = parent.parent() if hasattr(parent, 'parent') else None
        except:
            pass
        return "-Z", "+Y"  # sensible defaults

    def _refetch_all(self):
        """Re-fetch force results. Uses connection tab credentials."""
        # Get credentials from connection tab via parent
        api_key = project_id = ""
        parent = self.parent()
        while parent:
            if hasattr(parent, 'conn_tab'):
                api_key, project_id, _ = parent.conn_tab.get_credentials()
                break
            parent = parent.parent() if hasattr(parent, 'parent') else None

        # Fallback to stored cfg
        if not api_key and self._api_cfg:
            api_key    = self._api_cfg.get('api_key', '')
            project_id = self._api_cfg.get('project_id', '')

        if not api_key or not project_id:
            QMessageBox.warning(self, "No credentials",
                "Fill in API Key and Project ID in the Connection tab first.")
            return

        cfg = {'api_key': api_key, 'project_id': project_id}

        # If no results in memory, ask for sim/run IDs manually
        missing = [r for r in self._results if not r.get('forces') or
                   'note' in r.get('forces', {}) or 'error' in r.get('forces', {})]

        if not missing:
            # Offer to fetch from manually entered IDs
            dlg = ManualFetchDialog(self)
            from PyQt6.QtWidgets import QDialog
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            missing = dlg.get_entries()
            if not missing:
                return
            # Add to results table
            for entry in missing:
                if not any(r.get('key') == entry['key'] for r in self._results):
                    self._results.append(entry)
                    r = self.table.rowCount()
                    self.table.insertRow(r)
                    self.table.setItem(r, 0, QTableWidgetItem(entry['key']))
                    self.table.setItem(r, 1, QTableWidgetItem(str(entry.get('speed','?'))))
                    self.table.setItem(r, 2, QTableWidgetItem(str(entry.get('aoa','?'))))
                    self.table.setItem(r, 3, QTableWidgetItem(str(entry.get('density','?'))))

        self.btn_refetch.setText("Fetching...")
        self.btn_refetch.setEnabled(False)
        self._fetcher = FetchWorker(cfg, missing)
        self._fetcher.result_ready.connect(self._on_force_fetched)
        self._fetcher.done.connect(lambda: (
            self.btn_refetch.setText("↺ FETCH RESULTS"),
            self.btn_refetch.setEnabled(True),
            self._refresh_plot()
        ))
        self._fetcher.start()

    def _on_force_fetched(self, key, forces):
        # Find result index by key (not by table column 0 which now shows speed)
        row_idx = None
        for i, r in enumerate(self._results):
            if r.get('key') == key:
                r['forces'] = forces
                row_idx = i
                break
        if row_idx is None or row_idx >= self.table.rowCount():
            return
        fo = forces
        if 'error' in fo:
            err_item = QTableWidgetItem(fo['error'][:120])
            err_item.setForeground(QColor(ERROR))
            self.table.setItem(row_idx, 4, err_item)
        else:
            # Compute wind-frame Lift and Drag and store in forces dict
            r_entry = self._results[row_idx]
            try:
                aoa_deg    = float(r_entry.get('aoa', 0))
                flow_axis, lift_axis = self._get_axes()
                ld = compute_lift_drag(fo, aoa_deg, flow_axis, lift_axis)
                fo.update(ld)
            except Exception as e:
                fo['lift_err'] = str(e)

            for ci, fk in enumerate(['fx','fy','fz','mx','my'], start=4):
                v = fo.get(fk, '—')
                item = QTableWidgetItem(str(round(v,4)) if isinstance(v,float) else str(v))
                if isinstance(v, float):
                    item.setForeground(QColor(SUCCESS))
                self.table.setItem(row_idx, ci, item)

            # Show Lift and Drag in dedicated columns (9 and 10)
            for ci, fk in enumerate(['lift','drag'], start=9):
                v = fo.get(fk, '—')
                item = QTableWidgetItem(str(round(v,4)) if isinstance(v,float) else str(v))
                if isinstance(v, float):
                    item.setForeground(QColor(ACCENT))
                self.table.setItem(row_idx, ci, item)

    def _save_session(self):
        if not self._results:
            QMessageBox.information(self, "No data", "No results to save.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Save Session",
            f"simscale_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json",
            "JSON (*.json)")
        if not path:
            return
        with open(path, 'w') as f:
            json.dump(self._results, f, indent=2, default=str)
        QMessageBox.information(self, "Saved", "Session saved to:\n" + path)

    def _load_session(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Session", "", "JSON (*.json)")
        if not path:
            return
        with open(path) as f:
            data = json.load(f)
        entries = data if isinstance(data, list) else data.get('results', [])
        self.table.setRowCount(0)
        self._results = []
        for e in entries:
            self._results.append(e)
            r = self.table.rowCount()
            self.table.insertRow(r)
            vals = [e.get('speed',''), e.get('aoa',''), e.get('density','')]
            for c, v in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(str(v)))
            fo = e.get('forces', {})
            for ci, fk in enumerate(['fx','fy','fz','mx','my'], start=3):
                v = fo.get(fk, '—')
                item = QTableWidgetItem(str(round(v,4)) if isinstance(v,float) else str(v))
                if isinstance(v, float):
                    item.setForeground(QColor(SUCCESS))
                self.table.setItem(r, ci, item)
        self._refresh_plot()
        QMessageBox.information(self, "Loaded", f"Loaded {len(entries)} results. Click FETCH RESULTS to get missing force data.")

    def _export_csv(self):
        if not self._results:
            QMessageBox.information(self, "No data", "No results to export yet.")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Export CSV",
            f"simscale_results_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv",
            "CSV (*.csv)")
        if not path:
            return
        with open(path, 'w', newline='') as f:
            w = csv.writer(f)
            w.writerow(['sim_key','speed_ms','aoa_deg','density_kgm3',
                        'fx','fy','fz','mx','my','mz',
                        'lift_N','drag_N','L_D_ratio',
                        'sim_id','run_id','status'])
            for r in self._results:
                fo   = r.get('forces', {})
                lift = fo.get('lift', '')
                drag = fo.get('drag', '')
                try:
                    ld_ratio = round(float(lift)/float(drag), 4) if lift != '' and drag != '' and float(drag) != 0 else ''
                except Exception:
                    ld_ratio = ''
                w.writerow([
                    r.get('key',''), r.get('speed',''), r.get('aoa',''),
                    r.get('density',''),
                    fo.get('fx',''), fo.get('fy',''), fo.get('fz',''),
                    fo.get('mx',''), fo.get('my',''), fo.get('mz',''),
                    lift, drag, ld_ratio,
                    r.get('sim_id',''), r.get('run_id',''), r.get('status','')
                ])
        QMessageBox.information(self, "Exported", f"Saved to:\n{path}")

# ══════════════════════════════════════════════════════════════════
#  MANUAL FETCH DIALOG
# ══════════════════════════════════════════════════════════════════

class ManualFetchDialog(QDialog):
    """Dialog to enter sim_id/run_id pairs for fetching results manually."""
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Fetch Results — Enter Run IDs")
        self.setMinimumSize(640, 420)
        self.setStyleSheet(f"background:{PANEL}; color:{TEXT};")
        self._build()

    def _build(self):
        vl = QVBoxLayout(self)
        vl.setContentsMargins(20,16,20,16)
        vl.setSpacing(10)

        lbl = QLabel("Enter Simulation ID and Run ID for each run. Find them in the Execution log or SimScale URL.")
        lbl.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px;")
        lbl.setWordWrap(True)
        vl.addWidget(lbl)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ["Key/Name", "V (m/s)", "AoA (°)", "ρ (kg/m³)", "Simulation ID", "Run ID"])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(4, QHeaderView.ResizeMode.Stretch)
        hh.setSectionResizeMode(5, QHeaderView.ResizeMode.Stretch)
        vl.addWidget(self.table)

        btn_row = QHBoxLayout()
        b_add = QPushButton("+ ADD ROW"); b_add.setObjectName("accent")
        b_rem = QPushButton("- REMOVE");  b_rem.setObjectName("danger")
        b_load = QPushButton("LOAD SESSION JSON")
        btn_row.addWidget(b_add); btn_row.addWidget(b_rem)
        btn_row.addStretch(); btn_row.addWidget(b_load)
        vl.addLayout(btn_row)

        bb = QHBoxLayout()
        b_ok     = QPushButton("FETCH"); b_ok.setObjectName("success")
        b_cancel = QPushButton("CANCEL")
        bb.addStretch(); bb.addWidget(b_cancel); bb.addWidget(b_ok)
        vl.addLayout(bb)

        b_add.clicked.connect(self._add_row)
        b_rem.clicked.connect(self._remove_row)
        b_load.clicked.connect(self._load_session)
        b_ok.clicked.connect(self._accept)
        b_cancel.clicked.connect(self._reject)
        self._add_row()

    def _add_row(self):
        r = self.table.rowCount()
        self.table.insertRow(r)
        for c in range(6):
            self.table.setItem(r, c, QTableWidgetItem(""))

    def _remove_row(self):
        rows = sorted({i.row() for i in self.table.selectedItems()}, reverse=True)
        for r in rows:
            self.table.removeRow(r)

    def _load_session(self):
        path, _ = QFileDialog.getOpenFileName(self, "Load Session", "", "JSON (*.json)")
        if not path:
            return
        with open(path) as f:
            data = json.load(f)
        entries = data if isinstance(data, list) else data.get('results', [])
        self.table.setRowCount(0)
        for e in entries:
            r = self.table.rowCount()
            self.table.insertRow(r)
            self.table.setItem(r, 0, QTableWidgetItem(str(e.get('key', ''))))
            self.table.setItem(r, 1, QTableWidgetItem(str(e.get('speed', ''))))
            self.table.setItem(r, 2, QTableWidgetItem(str(e.get('aoa', ''))))
            self.table.setItem(r, 3, QTableWidgetItem(str(e.get('density', ''))))
            self.table.setItem(r, 4, QTableWidgetItem(str(e.get('sim_id', ''))))
            self.table.setItem(r, 5, QTableWidgetItem(str(e.get('run_id', ''))))

    def _accept(self):
        self.accept()

    def _reject(self):
        self.reject()

    def get_entries(self):
        entries = []
        for r in range(self.table.rowCount()):
            def cell(c): return (self.table.item(r,c) or QTableWidgetItem("")).text().strip()
            sim_id = cell(4); run_id = cell(5)
            if sim_id and run_id:
                entries.append({
                    'key':     cell(0) or f"run_{r}",
                    'speed':   cell(1) or '?',
                    'aoa':     cell(2) or '?',
                    'density': cell(3) or '?',
                    'sim_id':  sim_id,
                    'run_id':  run_id,
                })
        return entries


# ══════════════════════════════════════════════════════════════════
#  FETCH WORKER (re-fetch forces for finished runs)
# ══════════════════════════════════════════════════════════════════

class FetchWorker(QThread):
    result_ready = pyqtSignal(str, dict)
    done         = pyqtSignal()

    def __init__(self, api_cfg, runs):
        super().__init__()
        self.api_cfg = api_cfg
        self.runs    = runs  # list of result dicts with sim_id, run_id, key

    def run(self):
        try:
            with get_sdk_client(self.api_cfg['api_key']) as client:
                rapi = sim_sdk.SimulationRunsApi(client)
                for r in self.runs:
                    if not r.get('sim_id') or not r.get('run_id'):
                        continue
                    try:
                        forces = fetch_force_results(
                            rapi, self.api_cfg['project_id'],
                            r['sim_id'], r['run_id']
                        )
                    except Exception as fe:
                        forces = {'error': str(fe)[:200]}
                    self.result_ready.emit(r.get('key', '?'), forces)
        except Exception as e:
            self.result_ready.emit('__error__', {'error': str(e)[:300]})
        finally:
            self.done.emit()


# ══════════════════════════════════════════════════════════════════
#  PROJECT BROWSER TAB
# ══════════════════════════════════════════════════════════════════

import re as _re

def _parse_sim_name(name):
    """
    Parse V{speed}_AoA{aoa}_D{density} from simulation name.
    Returns (speed, aoa, density) as floats, or None if not parseable.
    """
    m = _re.search(
        r'V([0-9.]+)_AoA([+-]?[0-9.]+)_D([0-9.]+)',
        name or ''
    )
    if m:
        return float(m.group(1)), float(m.group(2)), float(m.group(3))
    return None


class BrowserWorker(QThread):
    """Loads all simulations and their runs from the project."""
    loaded  = pyqtSignal(list)   # list of dicts
    error   = pyqtSignal(str)

    def __init__(self, api_key, project_id):
        super().__init__()
        self.api_key    = api_key
        self.project_id = project_id

    def run(self):
        try:
            with get_sdk_client(self.api_key) as client:
                sapi = sim_sdk.SimulationsApi(client)
                rapi = sim_sdk.SimulationRunsApi(client)

                resp    = sapi.get_simulations(self.project_id)
                sims    = getattr(resp, 'embedded', []) or []
                results = []

                for sim in sims:
                    sim_id   = getattr(sim, 'simulation_id', None)
                    sim_name = getattr(sim, 'name', '')
                    parsed   = _parse_sim_name(sim_name)

                    try:
                        rr    = rapi.get_simulation_runs(self.project_id, sim_id)
                        runs  = getattr(rr, 'embedded', []) or []
                    except Exception:
                        runs = []

                    for run in runs:
                        run_id = getattr(run, 'run_id', None)
                        status = getattr(run, 'status', 'UNKNOWN')
                        results.append({
                            'sim_name': sim_name,
                            'sim_id':   sim_id,
                            'run_id':   run_id,
                            'run_name': getattr(run, 'name', ''),
                            'status':   status,
                            'speed':    parsed[0] if parsed else None,
                            'aoa':      parsed[1] if parsed else None,
                            'density':  parsed[2] if parsed else None,
                            'key':      sim_name,
                        })

                self.loaded.emit(results)
        except Exception as e:
            self.error.emit(str(e))


class ProjectBrowserTab(QWidget):
    import_requested = pyqtSignal(list)   # emits list of selected entries

    def __init__(self):
        super().__init__()
        self._all_entries = []
        self._build()

    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 12)
        root.setSpacing(10)

        # ── Toolbar ──────────────────────────────────────────────
        tb = QHBoxLayout()
        self.btn_load   = QPushButton("↺  LOAD PROJECT SIMS")
        self.btn_load.setObjectName("accent")
        self.btn_import = QPushButton("→  IMPORT SELECTED TO RESULTS")
        self.btn_import.setObjectName("success")
        self.btn_selall = QPushButton("SELECT ALL")
        self.btn_clrsel = QPushButton("CLEAR")
        self.filter_status = QComboBox()
        self.filter_status.addItems(["All statuses", "FINISHED", "RUNNING", "FAILED"])
        self.lbl_count = QLabel("0 simulations")
        self.lbl_count.setStyleSheet(f"color:{TEXT_DIM}")

        tb.addWidget(self.btn_load)
        tb.addWidget(self.filter_status)
        tb.addWidget(self.btn_selall)
        tb.addWidget(self.btn_clrsel)
        tb.addStretch()
        tb.addWidget(self.lbl_count)
        tb.addWidget(self.btn_import)
        root.addLayout(tb)

        # ── Tree table ───────────────────────────────────────────
        self.tree = QTableWidget(0, 7)
        self.tree.setHorizontalHeaderLabels([
            "✓", "Simulation", "V (m/s)", "AoA (°)", "ρ (kg/m³)", "Status", "Run ID"
        ])
        hh = self.tree.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed);   self.tree.setColumnWidth(0, 30)
        hh.setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in range(2, 7):
            hh.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents)
        self.tree.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.tree.verticalHeader().setVisible(False)
        root.addWidget(self.tree)

        # ── Status bar ───────────────────────────────────────────
        self.status_lbl = QLabel("")
        self.status_lbl.setStyleSheet(f"color:{TEXT_DIM}; font-size:10px;")
        root.addWidget(self.status_lbl)

        # ── Connect ──────────────────────────────────────────────
        self.btn_load.clicked.connect(self._load)
        self.btn_import.clicked.connect(self._import_selected)
        self.btn_selall.clicked.connect(self._select_all)
        self.btn_clrsel.clicked.connect(self._clear_selection)
        self.filter_status.currentTextChanged.connect(self._apply_filter)

    # ── Loading ──────────────────────────────────────────────────

    def _load(self):
        win = self.window()
        if not hasattr(win, 'conn_tab'):
            return
        creds = win.conn_tab.get_credentials()
        api_key, project_id = creds[0], creds[1]
        if not api_key or not project_id:
            QMessageBox.warning(self, "No credentials",
                "Fill in API Key and Project ID in the Connection tab first.")
            return

        self.btn_load.setText("Loading...")
        self.btn_load.setEnabled(False)
        self.status_lbl.setText("Fetching simulations from project...")
        self.tree.setRowCount(0)

        self._worker = BrowserWorker(api_key, project_id)
        self._worker.loaded.connect(self._on_loaded)
        self._worker.error.connect(self._on_error)
        self._worker.start()

    def _on_loaded(self, entries):
        self._all_entries = entries
        self.btn_load.setText("↺  LOAD PROJECT SIMS")
        self.btn_load.setEnabled(True)
        self._apply_filter()
        self.status_lbl.setText(
            f"Loaded {len(entries)} runs from project. "
            f"Select rows and click IMPORT SELECTED TO RESULTS.")

    def _on_error(self, msg):
        self.btn_load.setText("↺  LOAD PROJECT SIMS")
        self.btn_load.setEnabled(True)
        self.status_lbl.setStyleSheet(f"color:{ERROR}; font-size:10px;")
        self.status_lbl.setText(f"Error: {msg}")

    # ── Filtering & display ──────────────────────────────────────

    def _apply_filter(self):
        flt = self.filter_status.currentText()
        entries = [e for e in self._all_entries
                   if flt == "All statuses" or e.get('status') == flt]

        # Sort: density → speed → aoa
        def sort_key(e):
            return (
                e.get('density') or 0,
                e.get('speed')   or 0,
                e.get('aoa')     or 0,
            )
        entries = sorted(entries, key=sort_key)

        self.tree.setRowCount(0)
        prev_group = None

        for e in entries:
            group = (e.get('density'), e.get('speed'))

            # ── Group header row ──────────────────────────────────
            if group != prev_group and e.get('density') is not None:
                prev_group = group
                r = self.tree.rowCount()
                self.tree.insertRow(r)
                lbl = (f"  ρ = {e['density']} kg/m³   │   "
                       f"V = {e['speed']} m/s")
                hdr_item = QTableWidgetItem(lbl)
                hdr_item.setBackground(QColor(SURFACE))
                hdr_item.setForeground(QColor(ACCENT2))
                hdr_item.setFlags(Qt.ItemFlag.ItemIsEnabled)   # not selectable
                self.tree.setItem(r, 1, hdr_item)
                for c in [0,2,3,4,5,6]:
                    it = QTableWidgetItem("")
                    it.setBackground(QColor(SURFACE))
                    it.setFlags(Qt.ItemFlag.ItemIsEnabled)
                    self.tree.setItem(r, c, it)
                self.tree.setRowHeight(r, 22)

            # ── Data row ─────────────────────────────────────────
            r = self.tree.rowCount()
            self.tree.insertRow(r)

            # Checkbox column
            chk = QTableWidgetItem("☐")
            chk.setTextAlignment(Qt.AlignmentFlag.AlignCenter)
            chk.setData(Qt.ItemDataRole.UserRole, e)  # store full entry
            self.tree.setItem(r, 0, chk)

            vals = [
                e.get('sim_name', e.get('key', '')),
                str(e.get('speed', '?')),
                str(e.get('aoa',   '?')),
                str(e.get('density', '?')),
                e.get('status', '?'),
                str(e.get('run_id', ''))[:20] + '...' if e.get('run_id') else '',
            ]
            for c, v in enumerate(vals, 1):
                item = QTableWidgetItem(v)
                if c == 5:  # status
                    item.setForeground(QColor(STATUS_COLORS.get(v, TEXT)))
                self.tree.setItem(r, c, item)

        self.lbl_count.setText(f"{sum(1 for e in entries if e.get('run_id'))} runs")

        # Toggle checkbox on click
        self.tree.cellClicked.connect(self._toggle_check)

    def _toggle_check(self, row, col):
        if col != 0:
            return
        item = self.tree.item(row, 0)
        if item and item.data(Qt.ItemDataRole.UserRole):
            checked = item.text() == "☑"
            item.setText("☐" if checked else "☑")
            item.setForeground(QColor(ACCENT if not checked else TEXT_DIM))

    def _select_all(self):
        for r in range(self.tree.rowCount()):
            item = self.tree.item(r, 0)
            if item and item.data(Qt.ItemDataRole.UserRole):
                item.setText("☑")
                item.setForeground(QColor(ACCENT))

    def _clear_selection(self):
        for r in range(self.tree.rowCount()):
            item = self.tree.item(r, 0)
            if item and item.data(Qt.ItemDataRole.UserRole):
                item.setText("☐")
                item.setForeground(QColor(TEXT))

    # ── Import ───────────────────────────────────────────────────

    def _import_selected(self):
        selected = []
        for r in range(self.tree.rowCount()):
            item = self.tree.item(r, 0)
            if item and item.text() == "☑":
                e = item.data(Qt.ItemDataRole.UserRole)
                if e:
                    selected.append(e)
        if not selected:
            QMessageBox.information(self, "Nothing selected",
                "Check the ☐ boxes next to the runs you want to import.")
            return
        self.import_requested.emit(selected)
        QMessageBox.information(self, "Imported", f"{len(selected)} run(s) importados. Haz clic en FETCH RESULTS para descargar fuerzas.")


# ══════════════════════════════════════════════════════════════════
#  MAIN WINDOW
# ══════════════════════════════════════════════════════════════════

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("SimScale Parametric Sweep  ·  v1.0")
        self.setMinimumSize(1050, 720)
        self._build()

    def _build(self):
        central = QWidget()
        self.setCentralWidget(central)
        vl = QVBoxLayout(central)
        vl.setContentsMargins(0, 0, 0, 0)
        vl.setSpacing(0)

        # Title bar
        title_bar = QWidget()
        title_bar.setFixedHeight(48)
        title_bar.setStyleSheet(f"background: {PANEL}; border-bottom: 1px solid {BORDER};")
        tbl = QHBoxLayout(title_bar)
        tbl.setContentsMargins(20, 0, 20, 0)
        t1 = QLabel("SIMSCALE"); t1.setStyleSheet(f"color:{ACCENT}; font-size:15px; font-weight:bold; letter-spacing:4px;")
        t2 = QLabel("PARAMETRIC SWEEP"); t2.setStyleSheet(f"color:{TEXT_DIM}; font-size:11px; letter-spacing:3px;")
        tbl.addWidget(t1); tbl.addSpacing(10); tbl.addWidget(t2); tbl.addStretch()
        vl.addWidget(title_bar)

        # Tabs
        self.tabs = QTabWidget()
        self.conn_tab    = ConnectionTab()
        self.cfg_tab     = ConfigTab()
        self.exec_tab    = ExecutionTab()
        self.res_tab     = ResultsTab()
        self.browser_tab = ProjectBrowserTab()
        self.tabs.addTab(self.conn_tab,    "01  CONNECTION")
        self.tabs.addTab(self.cfg_tab,     "02  SWEEP CONFIG")
        self.tabs.addTab(self.exec_tab,    "03  EXECUTION")
        self.tabs.addTab(self.res_tab,     "04  RESULTS")
        self.tabs.addTab(self.browser_tab, "05  PROJECT BROWSER")
        vl.addWidget(self.tabs)

        # Wire up
        self.exec_tab.set_callbacks(self._on_start)
        if self.exec_tab.worker:
            self.exec_tab.worker.run_done.connect(self.res_tab.add_result)

        # Browser → Results import
        self.browser_tab.import_requested.connect(self._on_browser_import)

    def _on_browser_import(self, entries):
        """Import selected runs from browser into results tab."""
        added = 0
        for e in entries:
            key = e.get('key') or e.get('sim_name', '')
            if not any(r.get('key') == key for r in self.res_tab._results):
                self.res_tab._results.append(e)
                r = self.res_tab.table.rowCount()
                self.res_tab.table.insertRow(r)
                for c, v in enumerate([
                    e.get('sim_name', key),
                    str(e.get('speed', '?')),
                    str(e.get('aoa',   '?')),
                    str(e.get('density', '?')),
                ]):
                    self.res_tab.table.setItem(r, c, QTableWidgetItem(v))
                added += 1
        # Pass credentials to results tab for fetching
        creds = self.conn_tab.get_credentials()
        self.res_tab.set_api_config(creds[0], creds[1])
        # Switch to results tab
        self.tabs.setCurrentIndex(3)
        if added:
            self.res_tab.status_lbl.setText(
                f"{added} run(s) importados. Haz clic en FETCH RESULTS.")

    def _on_start(self):
        api_key, project_id, sim_id = self.conn_tab.get_credentials()
        if not all([api_key, project_id, sim_id]):
            QMessageBox.warning(self, "Missing config",
                "Please fill in API Key, Project ID, and Simulation ID\nin the Connection tab.")
            self.tabs.setCurrentIndex(0)
            return
        if not HAS_SDK:
            QMessageBox.critical(self, "SDK missing",
                "simscale-sdk is not installed.\n\n"
                "pip install git+https://github.com/SimScaleGmbH/simscale-python-sdk.git")
            return

        vel_cfgs = self.cfg_tab.get_velocity_configs()
        densities = self.cfg_tab.get_densities()
        flow_axis, lift_axis = self.cfg_tab.get_axes()

        if not vel_cfgs:
            QMessageBox.warning(self, "No velocities", "Add at least one velocity in Sweep Config.")
            self.tabs.setCurrentIndex(1); return
        if not densities:
            QMessageBox.warning(self, "No densities", "Add at least one density in Sweep Config.")
            self.tabs.setCurrentIndex(1); return

        total = sum(len(v['aoa_values']) for v in vel_cfgs) * len(densities)
        reply = QMessageBox.question(self, "Confirm Sweep",
            f"This will create and launch {total} simulations.\n\n"
            f"  Velocities : {len(vel_cfgs)}\n"
            f"  Densities  : {len(densities)}\n"
            f"  Total runs : {total}\n\n"
            f"  Flow axis  : {flow_axis}\n"
            f"  Lift axis  : {lift_axis}\n\n"
            "Proceed?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return

        cfg = {
            'api_key':    api_key,
            'project_id': project_id,
            'sim_id':     sim_id,
            'flow_axis':  flow_axis,
            'lift_axis':  lift_axis,
            'n_parallel': self.exec_tab.n_par_spin.value(),
            'densities':  densities,
            'velocity_configs': vel_cfgs,
        }

        self.exec_tab.start_worker(cfg)
        # Re-wire result signal after worker created
        self.exec_tab.worker.run_done.connect(self.res_tab.add_result)
        # Pass API credentials to results tab for re-fetching
        self.res_tab.set_api_config(cfg['api_key'], cfg['project_id'])
        self.tabs.setCurrentIndex(2)

# ══════════════════════════════════════════════════════════════════
#  ENTRY POINT
# ══════════════════════════════════════════════════════════════════

def main():
    app = QApplication(sys.argv)
    app.setStyleSheet(QSS)
    app.setStyle("Fusion")

    if not HAS_SDK:
        QMessageBox.warning(None, "SDK not found",
            "simscale-sdk is not installed.\n\n"
            "Install it with:\n"
            "pip install git+https://github.com/SimScaleGmbH/simscale-python-sdk.git\n\n"
            "The app will open but cannot connect to SimScale.")

    win = MainWindow()
    win.show()
    # Pre-fill credentials
    win.conn_tab.api_key.setText("306f35cc-8d9f-4947-bded-02699ef95dba")
    win.conn_tab.project_id.setText("8546052508224428289")
    win.conn_tab.sim_id.setText("4d7355a0-e5aa-4d15-a544-5cac630d3018")

    sys.exit(app.exec())

if __name__ == "__main__":
    main()

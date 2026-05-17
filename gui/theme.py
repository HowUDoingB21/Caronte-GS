"""
theme.py — Paletas de colores Noche / Día para la estación de tierra Caronte V1.
"""

NIGHT = {
    "bg":           "#0d1117",
    "bg2":          "#161b22",
    "bg3":          "#21262d",
    "border":       "#30363d",
    "text":         "#c9d1d9",
    "text_dim":     "#6e7681",
    "text_faint":   "#8b949e",
    "accent":       "#1f6feb",
    "accent_hover": "#388bfd",
    "ok":           "#2ecc71",
    "warn":         "#f39c12",
    "error":        "#e74c3c",
    "gps":          "#1abc9c",
    "phase_bg":     "#1f6feb",
    "plot_bg":      "#0d1117",
    "plot_fg":      "#c9d1d9",
    "btn_arm":      "#c0392b",
    "btn_arm_h":    "#e74c3c",
    "btn_disarm":   "#27ae60",
    "btn_disarm_h": "#2ecc71",
    "btn_test":     "#6e40c9",
    "btn_test_h":   "#8957e5",
    "indicator_off":"#21262d",
    "ind_off_text": "#555555",
    "name":         "night",
}

DAY = {
    "bg":           "#EAECF0",
    "bg2":          "#FFFFFF",
    "bg3":          "#D0D4DC",
    "border":       "#A0A8B8",
    "text":         "#1A1A1A",
    "text_dim":     "#3D3D3D",
    "text_faint":   "#5A5A5A",
    "accent":       "#0036AB",
    "accent_hover": "#0044D4",
    "ok":           "#1a7a3e",
    "warn":         "#b87800",
    "error":        "#b52020",
    "gps":          "#0e8a6e",
    "phase_bg":     "#0036AB",
    "plot_bg":      "#FFFFFF",
    "plot_fg":      "#1A1A1A",
    "btn_arm":      "#b52020",
    "btn_arm_h":    "#d42525",
    "btn_disarm":   "#1a7a3e",
    "btn_disarm_h": "#23a854",
    "btn_test":     "#0036AB",
    "btn_test_h":   "#0044D4",
    "indicator_off":"#D0D4DC",
    "ind_off_text": "#888888",
    "name":         "day",
}


def build_stylesheet(t: dict) -> str:
    return f"""
QMainWindow, QWidget {{
    background-color: {t['bg']};
    color: {t['text']};
}}
QSplitter::handle {{ background: {t['border']}; }}
QStatusBar {{ background: {t['bg2']}; color: {t['text_dim']}; font-size:10px; }}

QGroupBox {{
    border: 1px solid {t['border']};
    border-radius: 6px;
    margin-top: 10px;
    font-weight: bold;
    color: {t['text_faint']};
    font-size: 11px;
    background: {t['bg']};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 8px;
    padding: 0 4px;
    background: {t['bg']};
}}

QPushButton {{
    background: {t['bg3']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 5px;
    padding: 4px 10px;
    font-size: 11px;
}}
QPushButton:hover  {{ background: {t['border']}; }}
QPushButton:pressed {{ background: {t['bg']}; }}
QPushButton:disabled {{ background: {t['bg2']}; color: {t['ind_off_text']}; }}

QComboBox, QDoubleSpinBox, QSpinBox {{
    background: {t['bg2']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 4px;
    padding: 2px 6px;
}}
QComboBox QAbstractItemView {{
    background: {t['bg2']};
    color: {t['text']};
    selection-background-color: {t['accent']};
}}

QLabel {{ color: {t['text']}; }}

QTextEdit {{
    background: {t['bg2']};
    color: {t['text']};
    border: 1px solid {t['border']};
    border-radius: 4px;
}}

QScrollBar:vertical {{
    background: {t['bg2']};
    width: 8px;
}}
QScrollBar::handle:vertical {{
    background: {t['border']};
    border-radius: 4px;
}}
"""

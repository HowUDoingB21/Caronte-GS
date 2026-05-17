"""
main.py — Punto de entrada de la estación de tierra Caronte V1.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

os.environ["QT_OPENGL"] = "desktop"
os.environ["PYOPENGL_PLATFORM"] = "win32"

from PyQt6.QtWidgets import QApplication
from PyQt6.QtCore import Qt

# Estos atributos DEBEN configurarse antes de crear QApplication
QApplication.setAttribute(Qt.ApplicationAttribute.AA_UseDesktopOpenGL)
QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)

# Importar WebEngine aquí (antes de QApplication) para que se registre correctamente
from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa: F401


def main():
    QApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    app = QApplication(sys.argv)
    app.setApplicationName("Caronte V1 Ground Station")
    app.setOrganizationName("Orbital Dynamics")

    from main_window import MainWindow
    window = MainWindow()
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()

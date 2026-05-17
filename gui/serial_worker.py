"""
serial_worker.py — QThread para comunicación serial no bloqueante con el ESP32.
"""

import serial
import serial.tools.list_ports
from PyQt6.QtCore import QThread, pyqtSignal, QMutex, QMutexLocker
from protocol import PacketParser


class SerialWorker(QThread):
    """
    Lee el puerto serial en un hilo separado para no bloquear la GUI.
    Emite señales con cada paquete completo recibido.
    """

    # Señales
    packet_received = pyqtSignal(dict)          # Paquete decodificado
    connection_changed = pyqtSignal(bool, str)  # (conectado, mensaje)
    raw_bytes_received = pyqtSignal(bytes)       # Para debug

    def __init__(self, parent=None):
        super().__init__(parent)
        self._port:   str   = ""
        self._baud:   int   = 115200
        self._serial: serial.Serial | None = None
        self._running = False
        self._parser  = PacketParser()
        self._mutex   = QMutex()
        self._tx_queue: list[bytes] = []

    # ------------------------------------------------------------------
    def connect(self, port: str, baud: int = 115200):
        self._port = port
        self._baud = baud
        self._running = True
        if not self.isRunning():
            self.start()

    def disconnect(self):
        self._running = False
        self.wait(2000)

    def send(self, data: bytes):
        """Encolar datos para enviar — thread-safe."""
        with QMutexLocker(self._mutex):
            self._tx_queue.append(data)

    # ------------------------------------------------------------------
    def run(self):
        try:
            self._serial = serial.Serial(
                self._port, self._baud, timeout=0.05
            )
        except serial.SerialException as e:
            self.connection_changed.emit(False, str(e))
            return

        # Esperar cadena de handshake del ESP32
        self.connection_changed.emit(True, f"Conectado a {self._port}")
        ready = False
        wait_buf = b""
        for _ in range(100):   # timeout 5s
            chunk = self._serial.read(64)
            if chunk:
                wait_buf += chunk
                if b"CARONTE_GS_READY" in wait_buf:
                    ready = True
                    break
            self.msleep(50)

        if not ready:
            self.connection_changed.emit(False,
                "ESP32 no respondió (¿firmware cargado?)")
            self._serial.close()
            return

        self.connection_changed.emit(True, "Bridge listo ✓")

        while self._running:
            # Recibir
            try:
                data = self._serial.read(256)
            except serial.SerialException as e:
                self.connection_changed.emit(False, f"Error: {e}")
                break

            if data:
                self.raw_bytes_received.emit(data)
                pkts = self._parser.parse_bytes(data)
                for pkt in pkts:
                    self.packet_received.emit(pkt)

            # Transmitir cola pendiente
            with QMutexLocker(self._mutex):
                while self._tx_queue:
                    payload = self._tx_queue.pop(0)
                    try:
                        self._serial.write(payload)
                    except serial.SerialException:
                        pass

        if self._serial and self._serial.is_open:
            self._serial.close()
        self.connection_changed.emit(False, "Desconectado")

    # ------------------------------------------------------------------
    @staticmethod
    def list_ports() -> list[str]:
        return [p.device for p in serial.tools.list_ports.comports()]

"""
map_process.py — Proceso independiente para el mapa GPS.
Corre con WebEngine en su propio proceso, recibe posiciones por UDP.
"""

import sys
import os
import socket
import json

os.environ["QT_OPENGL"] = "desktop"

from PyQt6.QtWidgets import QApplication, QWidget, QVBoxLayout
from PyQt6.QtCore import Qt, QUrl, QTimer
from PyQt6.QtWebEngineWidgets import QWebEngineView
from PyQt6.QtWebEngineCore import QWebEngineSettings
import tempfile

UDP_PORT = 54322

DEFAULT_LAT = 20.6597
DEFAULT_LON = -103.3496

MAP_HTML = """<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8"/>
<style>
  body { margin:0; padding:0; background:#0d1117; }
  #map { width:100%; height:100vh; }
  .info-box {
    position:absolute; top:10px; right:10px; z-index:9999;
    background:rgba(13,17,23,0.88); color:#c9d1d9;
    padding:8px 12px; border-radius:6px;
    font-family:monospace; font-size:11px;
    border:1px solid #30363d; line-height:1.6;
    pointer-events:none;
  }
  .legend {
    position:absolute; bottom:30px; left:10px; z-index:9999;
    background:rgba(13,17,23,0.88); color:#c9d1d9;
    padding:6px 10px; border-radius:6px;
    font-family:monospace; font-size:10px;
    border:1px solid #30363d; line-height:1.8;
    pointer-events:none;
  }
</style>
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css"/>
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
</head>
<body>
<div id="map"></div>
<div class="info-box" id="infobox">Sin fix GPS</div>
<div class="legend">
  <svg width="14" height="14" viewBox="0 0 14 14" style="vertical-align:middle;margin-right:4px">
    <polygon points="7,0 14,14 7,10 0,14" fill="#e74c3c" stroke="#fff" stroke-width="1"/>
  </svg>Cohete &nbsp;
  <svg width="14" height="14" viewBox="0 0 14 14" style="vertical-align:middle;margin-right:4px">
    <circle cx="7" cy="7" r="6" fill="#2ecc71" stroke="#fff" stroke-width="1.5"/>
    <circle cx="7" cy="7" r="2.5" fill="#fff"/>
  </svg>Lanzamiento &nbsp;
  <svg width="14" height="14" viewBox="0 0 14 14" style="vertical-align:middle;margin-right:4px">
    <rect x="1" y="1" width="12" height="12" rx="2" fill="#f39c12" stroke="#fff" stroke-width="1.5"/>
    <text x="7" y="10" text-anchor="middle" font-size="9" fill="#fff" font-weight="bold">GS</text>
  </svg>Estación
</div>
<script>
var map = L.map('map', { center: [20.6597, -103.3496], zoom: 14 });
L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
  attribution: '© OpenStreetMap', maxZoom: 19
}).addTo(map);

function rocketIcon(h) {
  var svg = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32">' +
    '<g transform="rotate(' + h + ' 16 16)">' +
    '<polygon points="16,2 28,30 16,24 4,30" fill="#e74c3c" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/>' +
    '<circle cx="16" cy="16" r="3.5" fill="#fff" opacity="0.9"/>' +
    '</g></svg>';
  return L.divIcon({ html: svg, className: '', iconSize: [32,32], iconAnchor: [16,16] });
}

var gsIcon = L.divIcon({
  html: '<svg xmlns="http://www.w3.org/2000/svg" width="34" height="34" viewBox="0 0 34 34"><rect x="2" y="2" width="30" height="30" rx="5" fill="#f39c12" stroke="#fff" stroke-width="2"/><text x="17" y="22" text-anchor="middle" font-family="monospace" font-size="12" font-weight="bold" fill="#fff">GS</text></svg>',
  className: '', iconSize: [34,34], iconAnchor: [17,17]
});

var launchIcon = L.divIcon({
  html: '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10" fill="#2ecc71" stroke="#fff" stroke-width="2"/><circle cx="12" cy="12" r="4" fill="#fff"/></svg>',
  className: '', iconSize: [24,24], iconAnchor: [12,12]
});

var launchMarker=null, rocketMarker=null, gsMarker=null;
var polyline = L.polyline([], { color:'#e74c3c', weight:2.5, opacity:0.85 }).addTo(map);
var coords = [];

function updatePosition(lat, lon, alt, heading) {
  var ll = [lat, lon];
  coords.push(ll); polyline.setLatLngs(coords);
  if (!launchMarker)
    launchMarker = L.marker(ll, {icon:launchIcon}).bindPopup('<b>Lanzamiento</b>').addTo(map);
  if (!rocketMarker)
    rocketMarker = L.marker(ll, {icon:rocketIcon(heading), zIndexOffset:1000}).bindPopup('Caronte V1').addTo(map);
  else { rocketMarker.setLatLng(ll); rocketMarker.setIcon(rocketIcon(heading)); }
  map.panTo(ll);
  document.getElementById('infobox').innerHTML =
    '<b style="color:#e74c3c">▲ COHETE</b><br>LAT: '+lat.toFixed(6)+'<br>LON: '+lon.toFixed(6)+'<br>ALT: '+alt.toFixed(1)+' m' +
    (gsMarker ? '<hr style="border-color:#30363d;margin:4px 0"><b style="color:#f39c12">■ ESTACIÓN</b><br>LAT: '+gsMarker.getLatLng().lat.toFixed(6)+'<br>LON: '+gsMarker.getLatLng().lng.toFixed(6) : '');
}

function setGroundStation(lat, lon) {
  var ll = [lat, lon];
  if (!gsMarker) gsMarker = L.marker(ll, {icon:gsIcon, zIndexOffset:500}).bindPopup('<b>Estación de Tierra</b>').addTo(map);
  else gsMarker.setLatLng(ll);
}

function clearMap() {
  coords=[]; polyline.setLatLngs([]);
  if(launchMarker){map.removeLayer(launchMarker);launchMarker=null;}
  if(rocketMarker){map.removeLayer(rocketMarker);rocketMarker=null;}
  document.getElementById('infobox').innerHTML='Sin fix GPS';
}

if (navigator.geolocation) {
  navigator.geolocation.watchPosition(
    function(p){ setGroundStation(p.coords.latitude, p.coords.longitude); },
    function(e){ console.log('Geo error:',e.message); },
    { enableHighAccuracy:true, maximumAge:10000, timeout:15000 }
  );
}
</script>
</body>
</html>"""


class MapWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Caronte V1 — Mapa GPS")
        self.setMinimumSize(700, 500)
        self.setStyleSheet("background:#0d1117;")

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)

        self._view = QWebEngineView()
        settings = self._view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, True)

        # Conceder permiso de geolocalización automáticamente
        self._view.page().featurePermissionRequested.connect(self._grant_permission)

        lay.addWidget(self._view)

        tmp = os.path.join(tempfile.gettempdir(), "caronte_map.html")
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write(MAP_HTML)
        self._view.load(QUrl.fromLocalFile(tmp))

        # UDP socket para recibir posiciones
        self._sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sock.bind(('127.0.0.1', UDP_PORT))
        self._sock.setblocking(False)

        self._prev_lat = self._prev_lon = None

        timer = QTimer(self)
        timer.timeout.connect(self._poll)
        timer.start(200)   # 5Hz — suficiente para el mapa

    def _grant_permission(self, url, feature):
        from PyQt6.QtWebEngineCore import QWebEnginePage
        self._view.page().setFeaturePermission(
            url, feature,
            QWebEnginePage.PermissionPolicy.PermissionGrantedByUser)

    def _poll(self):
        last = None
        try:
            while True:
                data, _ = self._sock.recvfrom(1024)
                last = json.loads(data.decode())
        except BlockingIOError:
            pass
        if last is None:
            return

        if last.get("type") == "position":
            lat, lon, alt = last["lat"], last["lon"], last["alt"]
            heading = 0.0
            if self._prev_lat is not None:
                import math
                heading = math.degrees(math.atan2(
                    lon - self._prev_lon, lat - self._prev_lat)) % 360
            self._prev_lat, self._prev_lon = lat, lon
            self._view.page().runJavaScript(
                f"updatePosition({lat},{lon},{alt},{heading:.1f});")

        elif last.get("type") == "clear":
            self._view.page().runJavaScript("clearMap();")

    def closeEvent(self, event):
        self._sock.close()
        super().closeEvent(event)


if __name__ == "__main__":
    from PyQt6.QtCore import Qt
    QApplication.setAttribute(Qt.ApplicationAttribute.AA_ShareOpenGLContexts)
    from PyQt6.QtWebEngineWidgets import QWebEngineView  # noqa
    app = QApplication(sys.argv)
    w = MapWindow()
    w.show()
    sys.exit(app.exec())

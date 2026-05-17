# Caronte V1 — Ground Station

<p align="center">
  <b>Orbital Dynamics</b> — Experimental High-Power Rocketry
</p>

---

## Overview

PyQt6-based ground station for the Caronte V1 two-stage experimental sounding rocket. Receives real-time telemetry via LoRa (E32-900T20D) through an ESP32 bridge and provides full mission monitoring, command uplink, and post-flight analysis tools.

## Features

- **Real-time telemetry** — altitude, velocity, attitude, GPS, fin deflections
- **3D attitude visualizer** — live rocket mesh with roll/pitch/yaw
- **3D trajectory viewer** — flight path with phase-colored trail and auto-follow camera
- **GPS map** — live position on Leaflet map (separate process)
- **CSV telemetry recording** — one-click recording with live row count
- **Command uplink** — ARM/DISARM, PID gains, IMU calibration, ZUPT, RunCam
- **Event log** — phase transitions, pyro events, warnings with timestamps
- **Day/Night theme** — toggle for field conditions
- **AeroSim Analyzer** — CFD data processing and CL(α) inversion for fin control
- **SimScale Sweep GUI** — automated parametric CFD sweep via SimScale API

## Repository Structure

```
ground_station/
├── gui/
│   ├── main.py                 Entry point
│   ├── main_window.py          Main window — layout and packet dispatch
│   ├── protocol.py             Telemetry parser and command builder
│   ├── serial_worker.py        Serial port reader thread
│   ├── hud.py                  Top HUD — metrics and status indicators
│   ├── command_panel.py        Tab-based command panel (RAMPA/VUELO/DEBUG)
│   ├── event_log.py            Timestamped event log widget
│   ├── attitude_3d.py          3D attitude visualizer (pyqtgraph OpenGL)
│   ├── fin_display.py          4-fin deflection diagram
│   ├── flight_plot.py          Real-time altitude and velocity plots
│   ├── map_process.py          GPS map — separate process (Leaflet)
│   ├── trajectory_process.py   3D trajectory viewer — separate process
│   ├── telemetry_recorder.py   CSV telemetry recorder
│   ├── theme.py                Day/Night theme definitions
│   ├── aero_analysis_gui.py    CFD analysis and CL(α) inversion tool
│   ├── simscale_sweep_gui.py   SimScale parametric CFD sweep automation
│   └── requirements.txt        Python dependencies
│
└── esp32/
    ├── esp32_bridge/
    │   └── esp32_bridge.ino    Transparent LoRa to USB bridge
    └── fake_telemetry/
        └── fake_telemetry.ino  Full flight simulation for GS testing
```

## Installation

```bash
git clone https://github.com/HowUDoingB21/Caronte-GS.git
cd Caronte-GS
python -m venv venv
venv\Scripts\activate        # Windows
pip install -r gui/requirements.txt
```

## Running

```bash
python gui/main.py
```

## ESP32 Bridge Wiring

| E32-900T20D | ESP32 GPIO |
|-------------|-----------|
| TXD | 16 (RX2) |
| RXD | 17 (TX2) |
| M0 | 18 |
| M1 | 19 |
| AUX | 21 |
| VCC | 3.3V |
| GND | GND |

Connect ESP32 via USB → select COM port in GUI → click **Conectar**.
Status bar shows `Bridge listo` when handshake is complete.

## Testing Without Hardware

Flash `esp32/fake_telemetry.ino` to the ESP32. Simulates a complete two-stage flight.
Reset the ESP32 EN button to repeat the simulation.

## Command Panel Tabs

| Tab | Contents |
|-----|----------|
| RAMPA | ARM/DISARM, RunCam, IMU Calibration (6-pos), ZUPT |
| VUELO | PID gains (Pitch / Yaw / Roll) |
| DEBUG | Force phase, Test mode |

## Dependencies

| Package | Version | Purpose |
|---------|---------|---------|
| PyQt6 | 6.7.1 | GUI (pinned — newer versions have DLL issues on Windows) |
| pyqtgraph | latest | Real-time plots and 3D OpenGL |
| pyserial | latest | Serial communication |
| numpy | latest | Numerical processing |
| scipy | latest | Signal processing |
| matplotlib | latest | Plots in AeroSim Analyzer |

## License

Proprietary — Orbital Dynamics. All rights reserved.

---
*Caronte V1 REV 12.0 — Orbital Dynamics — 2026*

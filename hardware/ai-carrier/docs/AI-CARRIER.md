# OpenHelm AI Carrier

AI acceleration for computer vision and intelligent automation.

## Overview

The AI Carrier provides edge AI capabilities for the OpenHelm system:
- Hailo-8L M.2 AI accelerator (13 TOPS)
- 4x MIPI CSI-2 camera inputs
- Real-time object detection and tracking
- Computer vision for safety and navigation

**Cost:** ~$65 (+ ~$99 for Hailo-8L module) | **Location:** `hardware/ai-carrier/`

---

## Features

| Feature | Component | Notes |
|---------|-----------|-------|
| AI Accelerator | Hailo-8L M.2 | 13 TOPS, 2.5W typical |
| Interface | PCIe Gen3 x1 | Via Pi 5 PCIe FPC |
| Cameras | 4x CSI-2 | 15-pin FPC connectors |
| I2C Mux | TCA9548A | Camera control routing |
| Cooling | 30mm fan + heatsink | Active thermal management |

---

## Use Cases

### 1. Collision Avoidance
- AIS target correlation with visual
- Detect unlit vessels at night (thermal)
- Fishing boat/net detection
- Debris/container spotting

### 2. MOB Detection
- Crew tracking via cameras
- Automatic MOB alert
- Overboard trajectory prediction
- Search pattern guidance

### 3. Navigation Aids
- Buoy recognition and classification
- Lighthouse identification
- Channel marker detection
- Landmark recognition

### 4. Anchor Watch
- Dragging detection via visual reference
- Approaching vessel alerts
- Dinghy tracking
- Wildlife monitoring

---

## Connectors

| Connector | Type | Function |
|-----------|------|----------|
| J1 | M.2 Key A+E 2230 | Hailo-8L module |
| J2 | FPC 22-pin | Pi 5 PCIe connector |
| J3 | JST-XH 2-pin | Fan power |
| J4-J7 | FPC 15-pin | CSI-2 camera inputs |
| J8 | 2x20 Header | Pi GPIO |

---

## Camera Configuration

### Recommended Cameras

| Camera | Resolution | FOV | Use Case |
|--------|------------|-----|----------|
| Pi Camera 3 | 12MP | 75° | General monitoring |
| Pi Camera 3 Wide | 12MP | 120° | Panoramic views |
| Pi NoIR | 12MP | 62° | Night vision |
| FLIR Lepton 3.5 | 160x120 | 56° | Thermal imaging |

### Typical Setup

```
Camera 1 (Forward): Pi Camera 3 Wide - Collision avoidance
Camera 2 (Aft):     Pi Camera 3 - MOB detection
Camera 3 (Port):    Pi NoIR - Night/low light
Camera 4 (Stbd):    FLIR Lepton - Thermal
```

---

## AI Models

### Pre-trained Models

| Model | Purpose | FPS (Hailo-8L) |
|-------|---------|----------------|
| YOLOv8n | Object detection | 120+ |
| YOLOv8s-pose | Person tracking | 60+ |
| SSD-MobileNet | Fast detection | 200+ |
| Custom marine | Boats/buoys | 80+ |

### Model Installation

```bash
# Install Hailo SDK
pip install hailo_platform

# Download marine models
wget https://openhelm.io/models/marine_yolov8n.hef
wget https://openhelm.io/models/buoy_classifier.hef
wget https://openhelm.io/models/mob_detector.hef

# Test inference
python test_inference.py --model marine_yolov8n.hef
```

---

## Power Requirements

| State | Voltage | Current | Power |
|-------|---------|---------|-------|
| Idle | 3.3V + 1.8V | 0.5A | 2W |
| Inference | 3.3V + 1.8V | 0.8A | 2.5W |
| Peak | 3.3V + 1.8V | 1.2A | 4W |

### Power Rails

```
5V from Pi
    │
    ├── TPS62135 ──► 3.3V (Hailo I/O)
    │
    └── TPS62088 ──► 1.8V (Hailo Core)
```

---

## Thermal Management

### Operating Limits

| Condition | Temperature |
|-----------|-------------|
| Normal | < 70°C |
| Throttling | 80°C |
| Shutdown | 95°C |

### Cooling System

```
┌─────────────────────────┐
│  30mm Fan (PWM control) │
│        ↓↓↓↓            │
│  ┌──────────────────┐   │
│  │ 20x20x10 Heatsink│   │
│  │ ┌──────────────┐ │   │
│  │ │  Hailo-8L    │ │   │
│  │ │  M.2 Module  │ │   │
│  │ └──────────────┘ │   │
│  └──────────────────┘   │
└─────────────────────────┘
```

### Fan Control

```python
# PWM fan control based on Hailo temperature
import RPi.GPIO as GPIO

FAN_PIN = 18
TEMP_LOW = 50
TEMP_HIGH = 75

def set_fan_speed(temp):
    if temp < TEMP_LOW:
        duty = 0
    elif temp > TEMP_HIGH:
        duty = 100
    else:
        duty = (temp - TEMP_LOW) * 100 / (TEMP_HIGH - TEMP_LOW)
    pwm.ChangeDutyCycle(duty)
```

---

## Status LEDs

| LED | Color | State | Meaning |
|-----|-------|-------|---------|
| LED1 | Green | Solid | 3.3V power OK |
| LED2 | Blue | Blink | Inference active |
| LED3 | Red | Solid | Thermal warning |

---

## Software Integration

### Signal K Plugin

```javascript
// Vessel detection events
signalk.emit('openhelm.ai.detection', {
    timestamp: new Date().toISOString(),
    type: 'vessel',
    confidence: 0.95,
    bearing: 45.2,
    distance: 0.5,  // nautical miles
    classification: 'sailboat'
});
```

### OpenCPN Integration

```python
# Send MOB alert via UDP
import socket

def send_mob_alert(lat, lon):
    msg = f"$GLOMOB,{lat},{lon},A*00\r\n"
    sock.sendto(msg.encode(), ('127.0.0.1', 10110))
```

---

## Camera Calibration

### Intrinsic Calibration

```python
import cv2
import numpy as np

# Checkerboard calibration
ret, mtx, dist, rvecs, tvecs = cv2.calibrateCamera(
    objpoints, imgpoints, gray.shape[::-1], None, None
)

# Save calibration
np.savez('camera_calibration.npz', mtx=mtx, dist=dist)
```

### Bearing Calculation

```python
def pixel_to_bearing(x, image_width, fov_degrees, heading):
    """Convert pixel x-position to compass bearing."""
    center = image_width / 2
    offset_degrees = (x - center) / image_width * fov_degrees
    bearing = (heading + offset_degrees) % 360
    return bearing
```

---

## Performance Benchmarks

| Task | Model | Resolution | FPS |
|------|-------|------------|-----|
| Boat detection | YOLOv8n | 640x480 | 120 |
| MOB tracking | YOLOv8s-pose | 640x480 | 55 |
| Buoy classification | Custom | 224x224 | 180 |
| Multi-camera (4x) | YOLOv8n | 640x480 | 30/cam |

---

## Files

| File | Description |
|------|-------------|
| `bom/ai-carrier-bom.csv` | Complete parts list |
| `firmware/` | Fan control, LED drivers |
| `kicad/` | PCB design files |

---

## Assembly Notes

1. Handle Hailo-8L module with ESD precautions
2. Apply thermal pad between module and heatsink
3. Verify PCIe FPC cable orientation
4. Connect fan before powering on
5. Test with single camera before full configuration

---

## Purchasing Hailo-8L

The Hailo-8L module is not included in the BOM:

| Source | Part Number | Price |
|--------|-------------|-------|
| Hailo Direct | HAILO-8L-M.2-MOD | ~$99 |
| Arrow Electronics | HAILO-8L-M.2 | ~$99 |
| DigiKey | (Check availability) | ~$105 |

---

## License

**CERN-OHL-S-2.0** (Open Hardware License)

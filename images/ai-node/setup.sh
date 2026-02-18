#!/usr/bin/env bash
#
# OpenHelm AI Processing Node Setup Script
# Configures Hailo AI accelerator, video processing, and object detection
#

set -euo pipefail

log_info() {
    echo "[SETUP-AI] $*"
}

log_error() {
    echo "[SETUP-AI] ERROR: $*" >&2
}

# ============================================================================
# AI Directories
# ============================================================================
setup_ai_dirs() {
    log_info "Creating AI directories..."

    # Create directories
    mkdir -p /opt/openhelm/ai/{models,config,cache}
    mkdir -p /var/lib/openhelm/ai/{recordings,snapshots,detections}
    mkdir -p /var/log/openhelm/ai

    # Set permissions
    chown -R openhelm:openhelm /opt/openhelm/ai
    chown -R openhelm:openhelm /var/lib/openhelm/ai
    chown -R openhelm:openhelm /var/log/openhelm/ai

    log_info "AI directories created"
}

# ============================================================================
# Camera Configuration
# ============================================================================
setup_camera() {
    log_info "Configuring camera support..."

    # Enable camera in config.txt
    if ! grep -q "^camera_auto_detect=1" /boot/config.txt 2>/dev/null; then
        cat >> /boot/config.txt <<'EOF'

# Camera configuration
camera_auto_detect=1
dtoverlay=imx219
dtoverlay=imx477
dtoverlay=ov5647

# GPU memory for camera processing
gpu_mem=256
EOF
    fi

    # Create camera udev rules
    cat > /etc/udev/rules.d/99-camera.rules <<'EOF'
# USB cameras
SUBSYSTEM=="video4linux", MODE="0666"
KERNEL=="video*", MODE="0666"

# CSI cameras
SUBSYSTEM=="media", MODE="0666"
EOF

    # Create camera test script
    cat > /opt/openhelm/bin/camera-test.sh <<'EOF'
#!/bin/bash
# Camera test script

echo "Testing camera devices..."

# List video devices
echo "Video devices:"
v4l2-ctl --list-devices

# Test libcamera
echo ""
echo "Testing libcamera..."
libcamera-hello --list-cameras

# Capture test image
echo ""
echo "Capturing test image..."
libcamera-still -o /tmp/camera-test.jpg --nopreview -t 1000

if [ -f /tmp/camera-test.jpg ]; then
    echo "Camera test successful - image saved to /tmp/camera-test.jpg"
else
    echo "Camera test failed"
    exit 1
fi
EOF
    chmod +x /opt/openhelm/bin/camera-test.sh

    log_info "Camera configured"
}

# ============================================================================
# Hailo AI Accelerator Configuration
# ============================================================================
setup_hailo() {
    log_info "Configuring Hailo AI accelerator..."

    # Create Hailo configuration
    mkdir -p /etc/hailo

    # Create Hailo detection configuration
    cat > /etc/hailo/hailo.conf <<'EOF'
# OpenHelm Hailo Configuration

[general]
log_level = warning
device_count = auto

[performance]
power_mode = performance
batch_size = 8
timeout_ms = 1000

[models]
model_path = /opt/openhelm/ai/models
default_model = yolov8n
EOF

    # Create script to check Hailo status
    cat > /opt/openhelm/bin/hailo-status.sh <<'EOF'
#!/bin/bash
# Check Hailo accelerator status

echo "Checking Hailo AI accelerator..."

# Check if Hailo device is present
if lspci | grep -i hailo > /dev/null; then
    echo "Hailo PCIe device found:"
    lspci | grep -i hailo

    # Check driver status
    if lsmod | grep hailo > /dev/null; then
        echo "Hailo driver loaded"
    else
        echo "WARNING: Hailo driver not loaded"
    fi

    # Check hailort status
    if command -v hailortcli &> /dev/null; then
        echo ""
        echo "Hailo device info:"
        hailortcli fw-control identify
    fi
else
    echo "No Hailo device found"

    # Check for Coral TPU as alternative
    if lsusb | grep -i coral > /dev/null; then
        echo "Coral TPU found (alternative AI accelerator)"
    fi
fi
EOF
    chmod +x /opt/openhelm/bin/hailo-status.sh

    # Create Hailo installation script (run manually after adding Hailo repo)
    cat > /opt/openhelm/bin/install-hailo.sh <<'EOF'
#!/bin/bash
# Install Hailo AI accelerator support

set -e

echo "Installing Hailo AI support..."

# Add Hailo repository (requires registration)
# wget https://hailo.ai/repo/hailo.gpg -O /usr/share/keyrings/hailo.gpg
# echo "deb [signed-by=/usr/share/keyrings/hailo.gpg] https://hailo.ai/repo/ bookworm main" > /etc/apt/sources.list.d/hailo.list

# Install Hailo packages
# apt-get update
# apt-get install -y hailo-rt hailo-firmware hailort-drivers

# Load driver
# modprobe hailo

echo "Note: Manual repository setup required. Visit hailo.ai for instructions."
EOF
    chmod +x /opt/openhelm/bin/install-hailo.sh

    log_info "Hailo configuration prepared"
}

# ============================================================================
# Object Detection Service
# ============================================================================
setup_detection_service() {
    log_info "Setting up object detection service..."

    # Create object detection Python script
    cat > /opt/openhelm/ai/detect.py <<'EOF'
#!/usr/bin/env python3
"""
OpenHelm Object Detection Service
Detects vessels, obstacles, and navigation aids in video streams
"""

import argparse
import json
import logging
import sys
import time
from pathlib import Path

import cv2
import numpy as np

# Try to import Hailo runtime
try:
    from hailo_platform import HEF, VDevice, ConfigureParams
    HAILO_AVAILABLE = True
except ImportError:
    HAILO_AVAILABLE = False

# Try to import TensorFlow Lite
try:
    import tflite_runtime.interpreter as tflite
    TFLITE_AVAILABLE = True
except ImportError:
    TFLITE_AVAILABLE = False

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("openhelm-detect")


class ObjectDetector:
    """Object detection using available AI accelerator"""

    def __init__(self, model_path: str, use_hailo: bool = True):
        self.model_path = Path(model_path)
        self.use_hailo = use_hailo and HAILO_AVAILABLE

        # Marine object classes
        self.classes = [
            "vessel", "sailboat", "motorboat", "ship", "kayak",
            "buoy", "nav_marker", "lighthouse",
            "person", "swimmer",
            "obstacle", "debris", "log",
            "land", "dock", "pier"
        ]

        self._load_model()

    def _load_model(self):
        """Load detection model"""
        if self.use_hailo:
            logger.info("Loading model on Hailo accelerator")
            # Hailo model loading would go here
            pass
        elif TFLITE_AVAILABLE:
            logger.info("Loading TFLite model")
            self.interpreter = tflite.Interpreter(
                model_path=str(self.model_path)
            )
            self.interpreter.allocate_tensors()
        else:
            logger.warning("No AI accelerator available - using CPU")

    def detect(self, frame: np.ndarray) -> list:
        """Run detection on a frame"""
        detections = []

        # Detection logic would go here
        # Returns list of {class, confidence, bbox}

        return detections


def main():
    parser = argparse.ArgumentParser(description="OpenHelm Object Detection")
    parser.add_argument("--source", default="0", help="Video source")
    parser.add_argument("--model", default="/opt/openhelm/ai/models/marine_detect.tflite")
    parser.add_argument("--output", default="-", help="Output destination")
    parser.add_argument("--mqtt", help="MQTT broker address")
    args = parser.parse_args()

    detector = ObjectDetector(args.model)

    # Open video source
    if args.source.isdigit():
        cap = cv2.VideoCapture(int(args.source))
    else:
        cap = cv2.VideoCapture(args.source)

    if not cap.isOpened():
        logger.error(f"Cannot open video source: {args.source}")
        sys.exit(1)

    logger.info(f"Starting detection on {args.source}")

    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            detections = detector.detect(frame)

            # Output detections
            if detections:
                output = {
                    "timestamp": time.time(),
                    "detections": detections
                }
                print(json.dumps(output))

    except KeyboardInterrupt:
        logger.info("Stopping detection")
    finally:
        cap.release()


if __name__ == "__main__":
    main()
EOF
    chmod +x /opt/openhelm/ai/detect.py

    # Create systemd service for detection
    cat > /etc/systemd/system/openhelm-detect.service <<'EOF'
[Unit]
Description=OpenHelm Object Detection Service
After=network.target

[Service]
Type=simple
User=openhelm
Group=openhelm
WorkingDirectory=/opt/openhelm/ai
ExecStart=/usr/bin/python3 /opt/openhelm/ai/detect.py --source 0 --mqtt localhost
Restart=always
RestartSec=10
StandardOutput=journal
StandardError=journal

# GPU access
SupplementaryGroups=video render

[Install]
WantedBy=multi-user.target
EOF

    # Enable service (but don't start - needs camera configured)
    # systemctl enable openhelm-detect.service

    log_info "Object detection service configured"
}

# ============================================================================
# Video Streaming Service
# ============================================================================
setup_video_streaming() {
    log_info "Setting up video streaming..."

    # Create RTSP server configuration
    mkdir -p /etc/rtsp-simple-server
    cat > /etc/rtsp-simple-server/rtsp-simple-server.yml <<'EOF'
# OpenHelm RTSP Server Configuration

logLevel: warn
logDestinations: [stdout]

rtspAddress: :8554
rtspsAddress: :8322
rtpAddress: :8000
rtcpAddress: :8001

readTimeout: 10s
writeTimeout: 10s

paths:
  camera:
    source: rpiCamera
    rpiCameraWidth: 1920
    rpiCameraHeight: 1080
    rpiCameraFPS: 30

  processed:
    source: publisher

  all:
    source: redirect
    sourceRedirect: rtsp://localhost:8554/camera
EOF

    # Create systemd service for RTSP server
    cat > /etc/systemd/system/rtsp-server.service <<'EOF'
[Unit]
Description=RTSP Video Server
After=network.target

[Service]
Type=simple
ExecStart=/usr/bin/rtsp-simple-server /etc/rtsp-simple-server/rtsp-simple-server.yml
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF

    # Create GStreamer pipeline script for video processing
    cat > /opt/openhelm/bin/video-pipeline.sh <<'EOF'
#!/bin/bash
# OpenHelm video processing pipeline

# Input from camera
INPUT="libcamerasrc ! video/x-raw,width=1920,height=1080,framerate=30/1"

# Processing (resize for AI)
PROCESS="videoconvert ! videoscale ! video/x-raw,width=640,height=480"

# Output to RTSP
OUTPUT="x264enc tune=zerolatency ! rtph264pay ! udpsink host=127.0.0.1 port=8000"

# Run pipeline
gst-launch-1.0 $INPUT ! tee name=t \
    t. ! queue ! $OUTPUT \
    t. ! queue ! $PROCESS ! appsink name=ai_sink
EOF
    chmod +x /opt/openhelm/bin/video-pipeline.sh

    # Enable RTSP server (but don't start - needs camera)
    # systemctl enable rtsp-server.service

    log_info "Video streaming configured"
}

# ============================================================================
# AIS SDR Receiver
# ============================================================================
setup_ais_sdr() {
    log_info "Setting up AIS SDR receiver..."

    # Create AIS decoder configuration
    mkdir -p /etc/openhelm/ais
    cat > /etc/openhelm/ais/rtl_ais.conf <<'EOF'
# OpenHelm AIS SDR Configuration

# RTL-SDR device index
DEVICE=0

# AIS frequencies
FREQ_A=161975000
FREQ_B=162025000

# Output
OUTPUT_HOST=localhost
OUTPUT_PORT=10110

# Gain (auto = -1)
GAIN=-1

# PPM correction
PPM=0
EOF

    # Create AIS decoder script
    cat > /opt/openhelm/bin/ais-decoder.sh <<'EOF'
#!/bin/bash
# OpenHelm AIS SDR Decoder

source /etc/openhelm/ais/rtl_ais.conf

# Check for RTL-SDR device
if ! rtl_test -t > /dev/null 2>&1; then
    echo "No RTL-SDR device found"
    exit 1
fi

echo "Starting AIS decoder..."
rtl_ais -d $DEVICE -p $PPM -g $GAIN -n -h $OUTPUT_HOST -P $OUTPUT_PORT
EOF
    chmod +x /opt/openhelm/bin/ais-decoder.sh

    # Create systemd service for AIS decoder
    cat > /etc/systemd/system/ais-decoder.service <<'EOF'
[Unit]
Description=AIS SDR Decoder
After=network.target

[Service]
Type=simple
ExecStart=/opt/openhelm/bin/ais-decoder.sh
Restart=always
RestartSec=30
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

    # Don't enable by default - requires RTL-SDR hardware
    # systemctl enable ais-decoder.service

    log_info "AIS SDR receiver configured"
}

# ============================================================================
# AI Model Download Script
# ============================================================================
setup_model_downloader() {
    log_info "Creating model download script..."

    cat > /opt/openhelm/bin/download-models.sh <<'EOF'
#!/bin/bash
# Download AI models for OpenHelm

set -e

MODEL_DIR="/opt/openhelm/ai/models"
mkdir -p "$MODEL_DIR"

echo "Downloading AI models..."

# YOLOv8 nano model (general object detection)
if [ ! -f "$MODEL_DIR/yolov8n.tflite" ]; then
    echo "Downloading YOLOv8n model..."
    wget -q -O "$MODEL_DIR/yolov8n.tflite" \
        "https://github.com/ultralytics/assets/releases/download/v0.0.0/yolov8n.tflite"
fi

# COCO labels
if [ ! -f "$MODEL_DIR/coco_labels.txt" ]; then
    echo "Downloading COCO labels..."
    wget -q -O "$MODEL_DIR/coco_labels.txt" \
        "https://raw.githubusercontent.com/pjreddie/darknet/master/data/coco.names"
fi

echo "Models downloaded to $MODEL_DIR"
ls -la "$MODEL_DIR"
EOF
    chmod +x /opt/openhelm/bin/download-models.sh

    log_info "Model downloader created"
}

# ============================================================================
# Avahi Services for AI Node
# ============================================================================
setup_ai_avahi() {
    log_info "Configuring AI node Avahi services..."

    # Update OpenHelm service type
    cat > /etc/avahi/services/openhelm.service <<'EOF'
<?xml version="1.0" standalone='no'?>
<!DOCTYPE service-group SYSTEM "avahi-service.dtd">
<service-group>
  <name replace-wildcards="yes">OpenHelm AI on %h</name>
  <service>
    <type>_openhelm._tcp</type>
    <port>8080</port>
    <txt-record>version=1.0</txt-record>
    <txt-record>type=ai</txt-record>
  </service>
  <service>
    <type>_rtsp._tcp</type>
    <port>8554</port>
  </service>
</service-group>
EOF

    log_info "AI node Avahi services configured"
}

# ============================================================================
# Firewall Rules for AI Node
# ============================================================================
setup_ai_firewall() {
    log_info "Configuring AI node firewall rules..."

    # RTSP streaming
    ufw allow 8554/tcp comment 'RTSP'

    # RTP/RTCP
    ufw allow 8000:8001/udp comment 'RTP/RTCP'

    # AIS output port
    ufw allow from 192.168.4.0/24 to any port 10110 comment 'AIS NMEA'

    log_info "AI node firewall rules configured"
}

# ============================================================================
# GPU Memory Configuration
# ============================================================================
setup_gpu_memory() {
    log_info "Configuring GPU memory..."

    # Set GPU memory for video processing
    if ! grep -q "^gpu_mem=" /boot/config.txt 2>/dev/null; then
        echo "gpu_mem=256" >> /boot/config.txt
    fi

    # Enable V3D driver for better OpenGL performance
    if ! grep -q "^dtoverlay=vc4-kms-v3d" /boot/config.txt 2>/dev/null; then
        echo "dtoverlay=vc4-kms-v3d" >> /boot/config.txt
    fi

    log_info "GPU memory configured"
}

# ============================================================================
# Main
# ============================================================================
main() {
    log_info "Starting OpenHelm AI Node setup..."

    setup_ai_dirs
    setup_camera
    setup_gpu_memory
    setup_hailo
    setup_detection_service
    setup_video_streaming
    setup_ais_sdr
    setup_model_downloader
    setup_ai_avahi
    setup_ai_firewall

    # Update version file
    echo "AI Node" >> /opt/openhelm/version

    log_info "OpenHelm AI Node setup complete"
}

main "$@"

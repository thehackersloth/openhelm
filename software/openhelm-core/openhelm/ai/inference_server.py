"""AI Inference Server - Main entry point for OpenHelm AI node."""

import asyncio
import logging
import signal
import sys
import json
import time
from pathlib import Path
from typing import Dict, Optional

import yaml

try:
    import cv2
    CV2_AVAILABLE = True
except ImportError:
    CV2_AVAILABLE = False

from ..mqtt import MQTTClient
from .detector import ObjectDetector, HAILO_AVAILABLE
from .tracker import ObjectTracker
from .alerts import AlertManager

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


class CameraStream:
    """Manages a single camera stream."""

    def __init__(
        self,
        name: str,
        source: str,
        resolution: tuple,
        fps: int = 15
    ):
        self.name = name
        self.source = source
        self.resolution = resolution
        self.fps = fps
        self.cap = None
        self.running = False
        self.frame_count = 0
        self.last_frame_time = 0

    def open(self) -> bool:
        """Open the camera stream."""
        if not CV2_AVAILABLE:
            logger.warning(f"OpenCV not available - camera {self.name} in simulation mode")
            return True

        try:
            # Determine source type
            if self.source.startswith('/dev/'):
                # V4L2 device
                self.cap = cv2.VideoCapture(self.source, cv2.CAP_V4L2)
            elif self.source.startswith('rtsp://'):
                # RTSP stream
                self.cap = cv2.VideoCapture(self.source)
            else:
                # Try as device index
                self.cap = cv2.VideoCapture(int(self.source))

            if not self.cap.isOpened():
                logger.error(f"Failed to open camera {self.name}: {self.source}")
                return False

            # Set resolution
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.resolution[0])
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.resolution[1])
            self.cap.set(cv2.CAP_PROP_FPS, self.fps)

            self.running = True
            logger.info(f"Camera {self.name} opened: {self.source}")
            return True

        except Exception as e:
            logger.error(f"Error opening camera {self.name}: {e}")
            return False

    def read(self):
        """Read a frame from the camera."""
        if not CV2_AVAILABLE or self.cap is None:
            return None

        ret, frame = self.cap.read()
        if ret:
            self.frame_count += 1
            self.last_frame_time = time.time()
            return frame
        return None

    def close(self):
        """Close the camera stream."""
        self.running = False
        if self.cap:
            self.cap.release()
            self.cap = None
        logger.info(f"Camera {self.name} closed")


class InferenceServer:
    """Main AI inference server."""

    def __init__(self, config_path: str = "/etc/openhelm/hailo.yml"):
        self.config_path = Path(config_path)
        self.config = self._load_config()

        self.mqtt_client: Optional[MQTTClient] = None
        self.detector: Optional[ObjectDetector] = None
        self.tracker: Optional[ObjectTracker] = None
        self.alert_manager: Optional[AlertManager] = None
        self.cameras: Dict[str, CameraStream] = {}

        self.running = False
        self.stats = {
            "frames_processed": 0,
            "detections": 0,
            "alerts": 0,
            "fps": 0.0,
            "start_time": time.time(),
        }

    def _load_config(self) -> dict:
        """Load configuration from YAML file."""
        if self.config_path.exists():
            with open(self.config_path) as f:
                return yaml.safe_load(f)

        # Default configuration
        return {
            "hailo": {"device": "/dev/hailo0", "power_mode": "balanced"},
            "models": {
                "object_detection": {
                    "path": "/opt/openhelm/models/yolov8s_hailo8l.hef",
                    "confidence_threshold": 0.5,
                }
            },
            "cameras": {},
            "mqtt": {
                "broker": "mqtt.boat.local",
                "port": 1883,
                "topics": {
                    "detections": "openhelm/ai/detections",
                    "alerts": "openhelm/alerts/ai",
                    "status": "openhelm/status/ai",
                }
            },
            "inference": {
                "use_tracking": True,
                "tracking_max_age": 30,
            }
        }

    async def initialize(self):
        """Initialize all components."""
        logger.info("Initializing OpenHelm AI Inference Server")

        # Initialize MQTT
        mqtt_config = self.config.get("mqtt", {})
        try:
            self.mqtt_client = MQTTClient(
                broker=mqtt_config.get("broker", "mqtt.boat.local"),
                port=mqtt_config.get("port", 1883),
                client_id="openhelm-ai",
                username=mqtt_config.get("username"),
                password=mqtt_config.get("password"),
            )
            await self.mqtt_client.connect()
            logger.info("MQTT connected")
        except Exception as e:
            logger.warning(f"MQTT connection failed: {e}")

        # Initialize detector
        model_config = self.config.get("models", {}).get("object_detection", {})
        model_path = model_config.get("path", "/opt/openhelm/models/yolov8s_hailo8l.hef")

        if HAILO_AVAILABLE and Path(model_path).exists():
            try:
                self.detector = ObjectDetector(
                    model_path=model_path,
                    confidence_threshold=model_config.get("confidence_threshold", 0.5),
                    nms_threshold=model_config.get("nms_threshold", 0.45),
                )
                logger.info("Object detector initialized with Hailo")
            except Exception as e:
                logger.warning(f"Detector initialization failed: {e}")
        else:
            logger.warning("Running without object detection (Hailo not available)")

        # Initialize tracker
        inference_config = self.config.get("inference", {})
        if inference_config.get("use_tracking", True):
            self.tracker = ObjectTracker(
                max_age=inference_config.get("tracking_max_age", 30),
            )
            logger.info("Object tracker initialized")

        # Initialize alert manager
        self.alert_manager = AlertManager(
            mqtt_client=self.mqtt_client,
            alert_topic=mqtt_config.get("topics", {}).get("alerts", "openhelm/alerts/ai"),
        )
        logger.info("Alert manager initialized")

        # Initialize cameras
        for name, cam_config in self.config.get("cameras", {}).items():
            camera = CameraStream(
                name=name,
                source=cam_config.get("source", "/dev/video0"),
                resolution=tuple(cam_config.get("resolution", [1280, 720])),
                fps=cam_config.get("fps", 15),
            )
            if camera.open():
                self.cameras[name] = camera

        logger.info(f"Initialized {len(self.cameras)} cameras")

    async def process_frame(self, camera: CameraStream):
        """Process a single frame from a camera."""
        frame = camera.read()
        if frame is None:
            return

        self.stats["frames_processed"] += 1

        # Run detection
        detections = []
        if self.detector:
            detections = self.detector.detect(frame, camera_id=camera.name)
            self.stats["detections"] += len(detections)

        # Update tracker
        tracked_objects = []
        if self.tracker and detections:
            tracked_objects = self.tracker.update(detections)

        # Check for alerts
        if self.alert_manager and tracked_objects:
            alerts = self.alert_manager.process_tracks(tracked_objects, camera.name)
            self.stats["alerts"] += len(alerts)

        # Publish detections to MQTT
        if self.mqtt_client and detections:
            detection_topic = self.config.get("mqtt", {}).get("topics", {}).get(
                "detections", "openhelm/ai/detections"
            )
            payload = {
                "camera": camera.name,
                "timestamp": time.time(),
                "detections": [d.to_dict() for d in detections],
                "tracked_objects": [t.to_dict() for t in tracked_objects],
            }
            await self.mqtt_client.publish(detection_topic, json.dumps(payload))

    async def publish_status(self):
        """Publish status update to MQTT."""
        if not self.mqtt_client:
            return

        uptime = time.time() - self.stats["start_time"]
        fps = self.stats["frames_processed"] / uptime if uptime > 0 else 0

        status = {
            "timestamp": time.time(),
            "uptime_seconds": int(uptime),
            "frames_processed": self.stats["frames_processed"],
            "total_detections": self.stats["detections"],
            "total_alerts": self.stats["alerts"],
            "fps": round(fps, 2),
            "cameras": {
                name: {
                    "running": cam.running,
                    "frame_count": cam.frame_count,
                }
                for name, cam in self.cameras.items()
            },
            "hailo_available": HAILO_AVAILABLE,
            "detector_loaded": self.detector is not None,
        }

        status_topic = self.config.get("mqtt", {}).get("topics", {}).get(
            "status", "openhelm/status/ai"
        )
        await self.mqtt_client.publish(status_topic, json.dumps(status), retain=True)

    async def run(self):
        """Main processing loop."""
        self.running = True
        logger.info("Starting inference loop")

        status_interval = 10  # seconds
        last_status = 0

        while self.running:
            try:
                # Process each camera
                for camera in self.cameras.values():
                    if camera.running:
                        await self.process_frame(camera)

                # Publish status periodically
                now = time.time()
                if now - last_status > status_interval:
                    await self.publish_status()
                    last_status = now

                # Small delay to prevent CPU spinning
                await asyncio.sleep(0.01)

            except Exception as e:
                logger.error(f"Error in processing loop: {e}")
                await asyncio.sleep(1)

    async def shutdown(self):
        """Clean shutdown."""
        logger.info("Shutting down inference server")
        self.running = False

        # Close cameras
        for camera in self.cameras.values():
            camera.close()

        # Close detector
        if self.detector:
            self.detector.close()

        # Disconnect MQTT
        if self.mqtt_client:
            await self.mqtt_client.disconnect()

        logger.info("Shutdown complete")


async def main():
    """Entry point."""
    import os

    config_path = os.environ.get("OPENHELM_CONFIG", "/etc/openhelm/hailo.yml")
    server = InferenceServer(config_path)

    # Handle signals
    loop = asyncio.get_event_loop()

    def signal_handler():
        asyncio.create_task(server.shutdown())

    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, signal_handler)

    try:
        await server.initialize()
        await server.run()
    except Exception as e:
        logger.error(f"Server error: {e}")
        await server.shutdown()
        sys.exit(1)


if __name__ == "__main__":
    asyncio.run(main())

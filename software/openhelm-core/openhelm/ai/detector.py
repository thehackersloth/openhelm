"""Object detection using Hailo-8L accelerator."""

import time
import logging
from dataclasses import dataclass
from typing import List, Optional, Tuple
from pathlib import Path

try:
    from hailo_platform import HEF, VDevice, ConfigureParams
    HAILO_AVAILABLE = True
except ImportError:
    HAILO_AVAILABLE = False

import numpy as np

logger = logging.getLogger(__name__)


@dataclass
class Detection:
    """Single object detection result."""
    class_id: int
    class_name: str
    confidence: float
    bbox: Tuple[float, float, float, float]  # x1, y1, x2, y2 normalized
    timestamp: float
    camera_id: str = "unknown"

    @property
    def center(self) -> Tuple[float, float]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    @property
    def area(self) -> float:
        """Get area of bounding box (normalized)."""
        x1, y1, x2, y2 = self.bbox
        return (x2 - x1) * (y2 - y1)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON/MQTT."""
        return {
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 3),
            "bbox": [round(v, 4) for v in self.bbox],
            "center": [round(v, 4) for v in self.center],
            "area": round(self.area, 4),
            "timestamp": self.timestamp,
            "camera_id": self.camera_id,
        }


class ObjectDetector:
    """Hailo-8L based object detector for marine applications."""

    MARINE_CLASSES = [
        "person", "boat", "sailboat", "motorboat", "ship",
        "buoy", "kayak", "surfboard", "bird", "whale"
    ]

    def __init__(
        self,
        model_path: str,
        confidence_threshold: float = 0.5,
        nms_threshold: float = 0.45,
        device_id: int = 0,
    ):
        """Initialize detector with Hailo model.

        Args:
            model_path: Path to .hef model file
            confidence_threshold: Minimum confidence for detections
            nms_threshold: Non-maximum suppression threshold
            device_id: Hailo device ID (default 0)
        """
        self.model_path = Path(model_path)
        self.confidence_threshold = confidence_threshold
        self.nms_threshold = nms_threshold
        self.device_id = device_id

        self._device = None
        self._hef = None
        self._network_group = None
        self._input_vstreams = None
        self._output_vstreams = None

        # Load class names
        self.class_names = self._load_class_names()

        if HAILO_AVAILABLE:
            self._initialize_hailo()
        else:
            logger.warning("Hailo SDK not available - running in simulation mode")

    def _load_class_names(self) -> List[str]:
        """Load class names from file or use defaults."""
        names_path = self.model_path.with_suffix('.names')
        if names_path.exists():
            with open(names_path) as f:
                return [line.strip() for line in f]

        # Default COCO classes relevant to marine
        return [
            "person", "bicycle", "car", "motorcycle", "airplane", "bus", "train",
            "truck", "boat", "traffic light", "fire hydrant", "stop sign",
            "parking meter", "bench", "bird", "cat", "dog", "horse", "sheep",
            "cow", "elephant", "bear", "zebra", "giraffe", "backpack", "umbrella",
            "handbag", "tie", "suitcase", "frisbee", "skis", "snowboard",
            "sports ball", "kite", "baseball bat", "baseball glove", "skateboard",
            "surfboard", "tennis racket", "bottle", "wine glass", "cup", "fork",
            "knife", "spoon", "bowl", "banana", "apple", "sandwich", "orange",
            "broccoli", "carrot", "hot dog", "pizza", "donut", "cake", "chair",
            "couch", "potted plant", "bed", "dining table", "toilet", "tv",
            "laptop", "mouse", "remote", "keyboard", "cell phone", "microwave",
            "oven", "toaster", "sink", "refrigerator", "book", "clock", "vase",
            "scissors", "teddy bear", "hair drier", "toothbrush"
        ]

    def _initialize_hailo(self):
        """Initialize Hailo device and load model."""
        try:
            logger.info(f"Initializing Hailo device {self.device_id}")
            self._device = VDevice()

            logger.info(f"Loading model: {self.model_path}")
            self._hef = HEF(str(self.model_path))

            configure_params = ConfigureParams.create_from_hef(
                self._hef,
                interface=self._device.get_default_interface_type()
            )

            self._network_group = self._device.configure(
                self._hef, configure_params
            )[0]

            # Get input/output info
            input_vstream_info = self._hef.get_input_vstream_infos()
            output_vstream_info = self._hef.get_output_vstream_infos()

            self.input_shape = input_vstream_info[0].shape
            logger.info(f"Model input shape: {self.input_shape}")

        except Exception as e:
            logger.error(f"Failed to initialize Hailo: {e}")
            raise

    def preprocess(self, frame: np.ndarray) -> np.ndarray:
        """Preprocess frame for inference.

        Args:
            frame: BGR image from camera

        Returns:
            Preprocessed tensor ready for inference
        """
        import cv2

        # Resize to model input size
        h, w = self.input_shape[1:3] if len(self.input_shape) == 4 else self.input_shape[:2]
        resized = cv2.resize(frame, (w, h))

        # Convert BGR to RGB
        rgb = cv2.cvtColor(resized, cv2.COLOR_BGR2RGB)

        # Normalize to 0-1
        normalized = rgb.astype(np.float32) / 255.0

        # Add batch dimension if needed
        if len(self.input_shape) == 4:
            normalized = np.expand_dims(normalized, axis=0)

        return normalized

    def postprocess(
        self,
        outputs: np.ndarray,
        original_shape: Tuple[int, int],
        camera_id: str = "unknown"
    ) -> List[Detection]:
        """Postprocess model outputs to detections.

        Args:
            outputs: Raw model outputs
            original_shape: Original image (height, width)
            camera_id: Camera identifier

        Returns:
            List of Detection objects
        """
        detections = []
        timestamp = time.time()

        # Parse YOLO-style outputs
        # Format: [batch, num_boxes, 5 + num_classes]
        # 5 = x_center, y_center, width, height, objectness

        if len(outputs.shape) == 3:
            outputs = outputs[0]  # Remove batch dim

        for detection in outputs:
            objectness = detection[4]
            if objectness < self.confidence_threshold:
                continue

            class_probs = detection[5:]
            class_id = np.argmax(class_probs)
            confidence = objectness * class_probs[class_id]

            if confidence < self.confidence_threshold:
                continue

            # Convert to bbox coordinates
            x_center, y_center, w, h = detection[:4]
            x1 = (x_center - w / 2)
            y1 = (y_center - h / 2)
            x2 = (x_center + w / 2)
            y2 = (y_center + h / 2)

            # Clip to valid range
            x1 = max(0, min(1, x1))
            y1 = max(0, min(1, y1))
            x2 = max(0, min(1, x2))
            y2 = max(0, min(1, y2))

            class_name = self.class_names[class_id] if class_id < len(self.class_names) else f"class_{class_id}"

            detections.append(Detection(
                class_id=int(class_id),
                class_name=class_name,
                confidence=float(confidence),
                bbox=(x1, y1, x2, y2),
                timestamp=timestamp,
                camera_id=camera_id,
            ))

        # Apply NMS
        detections = self._nms(detections)

        return detections

    def _nms(self, detections: List[Detection]) -> List[Detection]:
        """Apply non-maximum suppression."""
        if not detections:
            return []

        # Sort by confidence
        detections = sorted(detections, key=lambda d: d.confidence, reverse=True)

        keep = []
        while detections:
            best = detections.pop(0)
            keep.append(best)

            detections = [
                d for d in detections
                if self._iou(best.bbox, d.bbox) < self.nms_threshold
            ]

        return keep

    @staticmethod
    def _iou(box1: Tuple, box2: Tuple) -> float:
        """Calculate intersection over union."""
        x1 = max(box1[0], box2[0])
        y1 = max(box1[1], box2[1])
        x2 = min(box1[2], box2[2])
        y2 = min(box1[3], box2[3])

        intersection = max(0, x2 - x1) * max(0, y2 - y1)

        area1 = (box1[2] - box1[0]) * (box1[3] - box1[1])
        area2 = (box2[2] - box2[0]) * (box2[3] - box2[1])

        union = area1 + area2 - intersection

        return intersection / union if union > 0 else 0

    def detect(
        self,
        frame: np.ndarray,
        camera_id: str = "unknown"
    ) -> List[Detection]:
        """Run detection on a frame.

        Args:
            frame: BGR image from camera
            camera_id: Camera identifier

        Returns:
            List of Detection objects
        """
        if not HAILO_AVAILABLE:
            # Simulation mode - return empty
            return []

        original_shape = frame.shape[:2]

        # Preprocess
        input_tensor = self.preprocess(frame)

        # Run inference
        with self._network_group.activate():
            outputs = self._network_group.run([input_tensor])

        # Postprocess
        detections = self.postprocess(
            outputs[0],
            original_shape,
            camera_id
        )

        return detections

    def close(self):
        """Release Hailo resources."""
        if self._network_group:
            self._network_group = None
        if self._device:
            self._device = None
        logger.info("Hailo resources released")

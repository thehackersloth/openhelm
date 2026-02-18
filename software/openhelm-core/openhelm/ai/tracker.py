"""Object tracking for maintaining identity across frames."""

import time
import logging
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple
from collections import deque

import numpy as np

from .detector import Detection

logger = logging.getLogger(__name__)


@dataclass
class TrackedObject:
    """A tracked object with history."""
    track_id: int
    class_name: str
    class_id: int
    first_seen: float
    last_seen: float
    confidence: float
    bbox: Tuple[float, float, float, float]
    velocity: Tuple[float, float] = (0.0, 0.0)  # pixels per second
    history: deque = field(default_factory=lambda: deque(maxlen=30))
    hit_count: int = 1
    miss_count: int = 0

    @property
    def age(self) -> float:
        """Time since first seen in seconds."""
        return time.time() - self.first_seen

    @property
    def time_since_update(self) -> float:
        """Time since last detection."""
        return time.time() - self.last_seen

    @property
    def center(self) -> Tuple[float, float]:
        """Get center point of bounding box."""
        x1, y1, x2, y2 = self.bbox
        return ((x1 + x2) / 2, (y1 + y2) / 2)

    def predict_position(self, dt: float = 1.0) -> Tuple[float, float]:
        """Predict future position based on velocity."""
        cx, cy = self.center
        vx, vy = self.velocity
        return (cx + vx * dt, cy + vy * dt)

    def to_dict(self) -> dict:
        """Convert to dictionary for JSON/MQTT."""
        return {
            "track_id": self.track_id,
            "class_id": self.class_id,
            "class_name": self.class_name,
            "confidence": round(self.confidence, 3),
            "bbox": [round(v, 4) for v in self.bbox],
            "center": [round(v, 4) for v in self.center],
            "velocity": [round(v, 4) for v in self.velocity],
            "age": round(self.age, 2),
            "hit_count": self.hit_count,
        }


class ObjectTracker:
    """Simple IoU-based object tracker."""

    def __init__(
        self,
        max_age: int = 30,  # frames
        min_hits: int = 3,
        iou_threshold: float = 0.3,
    ):
        """Initialize tracker.

        Args:
            max_age: Maximum frames to keep track without detection
            min_hits: Minimum detections before track is confirmed
            iou_threshold: Minimum IoU for matching
        """
        self.max_age = max_age
        self.min_hits = min_hits
        self.iou_threshold = iou_threshold

        self.tracks: Dict[int, TrackedObject] = {}
        self._next_id = 1
        self._frame_count = 0

    def update(self, detections: List[Detection]) -> List[TrackedObject]:
        """Update tracks with new detections.

        Args:
            detections: List of new detections

        Returns:
            List of confirmed tracked objects
        """
        self._frame_count += 1
        current_time = time.time()

        if not detections:
            # No detections - age all tracks
            self._age_tracks()
            return self._get_confirmed_tracks()

        if not self.tracks:
            # No existing tracks - create new ones
            for det in detections:
                self._create_track(det)
            return self._get_confirmed_tracks()

        # Match detections to existing tracks
        matched, unmatched_dets, unmatched_tracks = self._match(detections)

        # Update matched tracks
        for track_id, det in matched:
            self._update_track(track_id, det)

        # Create new tracks for unmatched detections
        for det in unmatched_dets:
            self._create_track(det)

        # Age unmatched tracks
        for track_id in unmatched_tracks:
            self.tracks[track_id].miss_count += 1

        # Remove old tracks
        self._prune_tracks()

        return self._get_confirmed_tracks()

    def _match(
        self,
        detections: List[Detection]
    ) -> Tuple[List[Tuple[int, Detection]], List[Detection], List[int]]:
        """Match detections to tracks using IoU."""
        if not self.tracks or not detections:
            return [], detections, list(self.tracks.keys())

        track_ids = list(self.tracks.keys())

        # Compute IoU matrix
        iou_matrix = np.zeros((len(track_ids), len(detections)))
        for i, track_id in enumerate(track_ids):
            track = self.tracks[track_id]
            for j, det in enumerate(detections):
                # Only match same class
                if det.class_id == track.class_id:
                    iou_matrix[i, j] = self._iou(track.bbox, det.bbox)

        # Greedy matching
        matched = []
        matched_tracks = set()
        matched_dets = set()

        while True:
            if iou_matrix.size == 0:
                break

            i, j = np.unravel_index(np.argmax(iou_matrix), iou_matrix.shape)

            if iou_matrix[i, j] < self.iou_threshold:
                break

            track_id = track_ids[i]
            matched.append((track_id, detections[j]))
            matched_tracks.add(track_id)
            matched_dets.add(j)

            # Remove matched row and column
            iou_matrix[i, :] = 0
            iou_matrix[:, j] = 0

        unmatched_dets = [d for i, d in enumerate(detections) if i not in matched_dets]
        unmatched_tracks = [t for t in track_ids if t not in matched_tracks]

        return matched, unmatched_dets, unmatched_tracks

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

    def _create_track(self, det: Detection) -> int:
        """Create a new track from detection."""
        track_id = self._next_id
        self._next_id += 1

        track = TrackedObject(
            track_id=track_id,
            class_name=det.class_name,
            class_id=det.class_id,
            first_seen=det.timestamp,
            last_seen=det.timestamp,
            confidence=det.confidence,
            bbox=det.bbox,
        )
        track.history.append((det.timestamp, det.bbox))

        self.tracks[track_id] = track
        logger.debug(f"Created track {track_id} for {det.class_name}")

        return track_id

    def _update_track(self, track_id: int, det: Detection):
        """Update existing track with new detection."""
        track = self.tracks[track_id]

        # Calculate velocity
        if track.history:
            prev_time, prev_bbox = track.history[-1]
            dt = det.timestamp - prev_time
            if dt > 0:
                prev_cx = (prev_bbox[0] + prev_bbox[2]) / 2
                prev_cy = (prev_bbox[1] + prev_bbox[3]) / 2
                curr_cx = (det.bbox[0] + det.bbox[2]) / 2
                curr_cy = (det.bbox[1] + det.bbox[3]) / 2

                vx = (curr_cx - prev_cx) / dt
                vy = (curr_cy - prev_cy) / dt

                # Smooth velocity with exponential moving average
                alpha = 0.3
                track.velocity = (
                    alpha * vx + (1 - alpha) * track.velocity[0],
                    alpha * vy + (1 - alpha) * track.velocity[1],
                )

        # Update track
        track.last_seen = det.timestamp
        track.confidence = det.confidence
        track.bbox = det.bbox
        track.hit_count += 1
        track.miss_count = 0
        track.history.append((det.timestamp, det.bbox))

    def _age_tracks(self):
        """Age all tracks (no detections this frame)."""
        for track in self.tracks.values():
            track.miss_count += 1

    def _prune_tracks(self):
        """Remove tracks that haven't been seen recently."""
        to_remove = []
        for track_id, track in self.tracks.items():
            if track.miss_count > self.max_age:
                to_remove.append(track_id)
                logger.debug(f"Removing track {track_id} (age: {track.miss_count})")

        for track_id in to_remove:
            del self.tracks[track_id]

    def _get_confirmed_tracks(self) -> List[TrackedObject]:
        """Get tracks that have been confirmed (minimum hits)."""
        return [
            track for track in self.tracks.values()
            if track.hit_count >= self.min_hits and track.miss_count == 0
        ]

    def get_all_tracks(self) -> List[TrackedObject]:
        """Get all active tracks."""
        return list(self.tracks.values())

    def clear(self):
        """Clear all tracks."""
        self.tracks.clear()
        self._frame_count = 0

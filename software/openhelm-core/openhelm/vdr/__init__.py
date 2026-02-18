"""
Voyage Data Recorder (VDR) system for OpenHelm.

Provides continuous recording of vessel data for safety, insurance,
and regulatory compliance. Based on IMO performance standards.

Components:
- recorder: Continuous instrument data recording
- video: Camera feed recording with loop buffer
- audio: VHF and bridge audio recording (optional)
- incident: Incident capture and preservation
- playback: Data replay and export

The VDR stores data on the NAS node with automatic cleanup
based on configurable retention policies.
"""

from openhelm.vdr.recorder import (
    VDRRecorder,
    DataCategory,
    RecordingConfig,
)
from openhelm.vdr.video import (
    VideoRecorder,
    CameraConfig,
    VideoOverlay,
)
from openhelm.vdr.audio import (
    AudioRecorder,
    AudioSource,
    AudioConfig,
)
from openhelm.vdr.incident import (
    IncidentCapture,
    Incident,
    IncidentTrigger,
    IncidentExporter,
)
from openhelm.vdr.playback import (
    VDRPlayback,
    VoyageExporter,
    PlaybackSession,
)

__all__ = [
    # Recorder
    "VDRRecorder",
    "DataCategory",
    "RecordingConfig",
    # Video
    "VideoRecorder",
    "CameraConfig",
    "VideoOverlay",
    # Audio
    "AudioRecorder",
    "AudioSource",
    "AudioConfig",
    # Incident
    "IncidentCapture",
    "Incident",
    "IncidentTrigger",
    "IncidentExporter",
    # Playback
    "VDRPlayback",
    "VoyageExporter",
    "PlaybackSession",
]

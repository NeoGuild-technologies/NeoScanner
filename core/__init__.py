"""
NeoScanner Core - Capture sources, reconstruction pipelines, and processing.

Modules:
- capture: Camera-agnostic capture sources (webcam, video, images, OAK-D)
- reconstruction: 3D reconstruction engines (photogrammetry, depth fusion)
- processing: Point cloud and mesh processing
- storage: Project and session persistence
"""

from .capture import (
    CaptureSource,
    CaptureFrame,
    CaptureSourceType,
    CameraIntrinsics,
    WebcamCapture,
    VideoFileCapture,
    ImageFolderCapture,
)

__all__ = [
    # Capture
    "CaptureSource",
    "CaptureFrame",
    "CaptureSourceType",
    "CameraIntrinsics",
    "WebcamCapture",
    "VideoFileCapture",
    "ImageFolderCapture",
]

# OAK-D support is optional
try:
    from .capture.oak import OakCapture, OakDevice, OakCalibration, DEPTHAI_AVAILABLE
    __all__.extend(["OakCapture", "OakDevice", "OakCalibration", "DEPTHAI_AVAILABLE"])
except ImportError:
    DEPTHAI_AVAILABLE = False
    __all__.append("DEPTHAI_AVAILABLE")

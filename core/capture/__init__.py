"""
NeoScanner Capture Layer

Camera-agnostic capture sources:
- RGB capture (webcam, video file, image folder)
- OAK-D Pro (optional, provides depth + AI features)
"""

from .base import CaptureSource, CaptureFrame, CaptureSourceType, CameraIntrinsics
from .webcam import WebcamCapture
from .video_file import VideoFileCapture
from .image_folder import ImageFolderCapture

__all__ = [
    "CaptureSource",
    "CaptureFrame",
    "CaptureSourceType",
    "CameraIntrinsics",
    "WebcamCapture",
    "VideoFileCapture",
    "ImageFolderCapture",
]

# OAK-D Pro support is optional
try:
    from .oak import OakCapture, OakDevice
    __all__.extend(["OakCapture", "OakDevice"])
    OAK_AVAILABLE = True
except ImportError:
    OAK_AVAILABLE = False

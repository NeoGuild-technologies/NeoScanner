"""
Abstract capture source interface.

All capture sources (webcam, video, images, OAK-D) implement this interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Tuple, List, Iterator
from pathlib import Path
import numpy as np
from numpy.typing import NDArray


class CaptureSourceType(str, Enum):
    """Types of capture sources."""
    WEBCAM = "webcam"
    VIDEO_FILE = "video_file"
    IMAGE_FOLDER = "image_folder"
    OAK_RGB = "oak_rgb"
    OAK_RGBD = "oak_rgbd"


@dataclass
class CameraIntrinsics:
    """Camera intrinsic parameters."""
    width: int
    height: int
    fx: float  # Focal length x (pixels)
    fy: float  # Focal length y (pixels)
    cx: float  # Principal point x
    cy: float  # Principal point y
    distortion: Optional[Tuple[float, ...]] = None  # Distortion coefficients
    
    def to_matrix(self) -> NDArray[np.float64]:
        """Return 3x3 intrinsic matrix K."""
        return np.array([
            [self.fx, 0, self.cx],
            [0, self.fy, self.cy],
            [0, 0, 1]
        ], dtype=np.float64)
    
    @classmethod
    def estimate_from_resolution(cls, width: int, height: int) -> "CameraIntrinsics":
        """
        Estimate reasonable intrinsics from resolution.
        Assumes typical ~60 degree FOV webcam.
        """
        # Approximate focal length for ~60 degree horizontal FOV
        fx = fy = width * 0.9  # Rough estimate
        cx = width / 2.0
        cy = height / 2.0
        return cls(width=width, height=height, fx=fx, fy=fy, cx=cx, cy=cy)


@dataclass
class CaptureFrame:
    """A single captured frame."""
    rgb: NDArray[np.uint8]  # HxWx3 RGB image
    timestamp: float  # Unix timestamp in seconds
    frame_index: int  # Frame number in sequence
    
    # Optional depth data (OAK-D only)
    depth: Optional[NDArray[np.uint16]] = None  # HxW depth in millimeters
    confidence: Optional[NDArray[np.uint8]] = None  # HxW confidence map
    
    # Optional metadata
    intrinsics: Optional[CameraIntrinsics] = None
    
    @property
    def has_depth(self) -> bool:
        """Whether this frame has depth data."""
        return self.depth is not None
    
    @property
    def resolution(self) -> Tuple[int, int]:
        """Return (width, height)."""
        return (self.rgb.shape[1], self.rgb.shape[0])
    
    def depth_meters(self) -> Optional[NDArray[np.float32]]:
        """Return depth in meters if available."""
        if self.depth is None:
            return None
        return self.depth.astype(np.float32) / 1000.0


@dataclass
class CaptureSourceInfo:
    """Information about a capture source."""
    source_type: CaptureSourceType
    name: str
    device_id: Optional[str] = None
    resolution: Optional[Tuple[int, int]] = None
    fps: Optional[float] = None
    has_depth: bool = False
    description: str = ""


class CaptureSource(ABC):
    """
    Abstract base class for all capture sources.
    
    Implementations:
    - WebcamCapture: System webcam via OpenCV
    - VideoFileCapture: Import from video file
    - ImageFolderCapture: Import from folder of images
    - OakCapture: OAK-D Pro RGB and/or depth
    """
    
    @abstractmethod
    def open(self) -> bool:
        """
        Open/connect to the capture source.
        
        Returns:
            True if successful, False otherwise.
        """
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close/disconnect the capture source."""
        pass
    
    @abstractmethod
    def read_frame(self) -> Optional[CaptureFrame]:
        """
        Read the next frame.
        
        Returns:
            CaptureFrame if successful, None if no more frames or error.
        """
        pass
    
    @abstractmethod
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        """
        Get camera intrinsics if available.
        
        Returns:
            CameraIntrinsics if known, None otherwise.
        """
        pass
    
    @property
    @abstractmethod
    def source_type(self) -> CaptureSourceType:
        """Return the capture source type."""
        pass
    
    @property
    @abstractmethod
    def has_depth(self) -> bool:
        """Whether this source provides depth data."""
        pass
    
    @property
    @abstractmethod
    def is_open(self) -> bool:
        """Whether the source is currently open."""
        pass
    
    @property
    def is_live(self) -> bool:
        """Whether this is a live source (vs recorded/imported)."""
        return self.source_type in (
            CaptureSourceType.WEBCAM,
            CaptureSourceType.OAK_RGB,
            CaptureSourceType.OAK_RGBD,
        )
    
    @property
    def is_seekable(self) -> bool:
        """Whether frames can be seeked (non-live sources)."""
        return not self.is_live
    
    def seek(self, frame_index: int) -> bool:
        """
        Seek to a specific frame (for non-live sources).
        
        Returns:
            True if successful, False if not supported or failed.
        """
        return False  # Default: not supported
    
    @property
    def frame_count(self) -> Optional[int]:
        """Total number of frames if known (non-live sources)."""
        return None
    
    @property
    def fps(self) -> Optional[float]:
        """Frames per second if known."""
        return None
    
    def get_info(self) -> CaptureSourceInfo:
        """Get info about this capture source."""
        intrinsics = self.get_intrinsics()
        return CaptureSourceInfo(
            source_type=self.source_type,
            name=self.__class__.__name__,
            resolution=(intrinsics.width, intrinsics.height) if intrinsics else None,
            fps=self.fps,
            has_depth=self.has_depth,
        )
    
    def __iter__(self) -> Iterator[CaptureFrame]:
        """Iterate over all frames."""
        if not self.is_open:
            if not self.open():
                return
        
        while True:
            frame = self.read_frame()
            if frame is None:
                break
            yield frame
    
    def __enter__(self) -> "CaptureSource":
        """Context manager entry."""
        self.open()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb) -> None:
        """Context manager exit."""
        self.close()


def enumerate_webcams() -> List[CaptureSourceInfo]:
    """
    Enumerate available webcams.
    
    Returns:
        List of CaptureSourceInfo for each detected webcam.
    """
    import cv2
    import os
    import sys
    
    webcams = []
    
    # Suppress stderr temporarily for OpenCV/FFmpeg/V4L warnings during enumeration
    stderr_fd = os.dup(2)
    devnull = os.open(os.devnull, os.O_WRONLY)
    os.dup2(devnull, 2)
    
    try:
        # Try first 10 device indices
        for i in range(10):
            cap = cv2.VideoCapture(i)
            if cap.isOpened():
                width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
                height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
                fps = cap.get(cv2.CAP_PROP_FPS)
                cap.release()
                
                webcams.append(CaptureSourceInfo(
                    source_type=CaptureSourceType.WEBCAM,
                    name=f"Webcam {i}",
                    device_id=str(i),
                    resolution=(width, height),
                    fps=fps if fps > 0 else None,
                    has_depth=False,
                ))
            else:
                break  # Stop at first missing index
    finally:
        # Restore stderr
        os.dup2(stderr_fd, 2)
        os.close(devnull)
        os.close(stderr_fd)
    
    return webcams

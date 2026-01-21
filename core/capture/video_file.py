"""
Video file capture source.
"""

from typing import Optional, Tuple, List
from pathlib import Path
import cv2
import numpy as np
from loguru import logger

from .base import (
    CaptureSource,
    CaptureFrame,
    CaptureSourceType,
    CameraIntrinsics,
)


class VideoFileCapture(CaptureSource):
    """
    Capture from video file using OpenCV.
    
    Supports common formats: MP4, AVI, MOV, MKV, etc.
    
    Example:
        with VideoFileCapture("scan.mp4") as video:
            print(f"Total frames: {video.frame_count}")
            for frame in video:
                process(frame.rgb)
    """
    
    SUPPORTED_EXTENSIONS = {".mp4", ".avi", ".mov", ".mkv", ".webm", ".m4v"}
    
    def __init__(self, video_path: Path | str):
        """
        Initialize video file capture.
        
        Args:
            video_path: Path to video file
        """
        self._path = Path(video_path)
        self._cap: Optional[cv2.VideoCapture] = None
        self._frame_index = 0
        self._total_frames: Optional[int] = None
        self._intrinsics: Optional[CameraIntrinsics] = None
        self._fps: Optional[float] = None
    
    @property
    def source_type(self) -> CaptureSourceType:
        return CaptureSourceType.VIDEO_FILE
    
    @property
    def has_depth(self) -> bool:
        return False
    
    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()
    
    @property
    def fps(self) -> Optional[float]:
        return self._fps
    
    @property
    def frame_count(self) -> Optional[int]:
        return self._total_frames
    
    @property
    def is_seekable(self) -> bool:
        return True
    
    @property
    def path(self) -> Path:
        return self._path
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Total video duration in seconds."""
        if self._total_frames and self._fps:
            return self._total_frames / self._fps
        return None
    
    def open(self) -> bool:
        """Open video file."""
        if not self._path.exists():
            logger.error(f"Video file not found: {self._path}")
            return False
        
        if self._path.suffix.lower() not in self.SUPPORTED_EXTENSIONS:
            logger.warning(f"Unusual video extension: {self._path.suffix}")
        
        try:
            self._cap = cv2.VideoCapture(str(self._path))
            
            if not self._cap.isOpened():
                logger.error(f"Failed to open video: {self._path}")
                return False
            
            # Read video properties
            width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self._fps = self._cap.get(cv2.CAP_PROP_FPS)
            self._total_frames = int(self._cap.get(cv2.CAP_PROP_FRAME_COUNT))
            
            # Estimate intrinsics
            self._intrinsics = CameraIntrinsics.estimate_from_resolution(width, height)
            
            self._frame_index = 0
            
            logger.info(
                f"Opened video: {self._path.name} "
                f"({width}x{height}, {self._total_frames} frames @ {self._fps:.1f} FPS)"
            )
            return True
            
        except Exception as e:
            logger.error(f"Error opening video: {e}")
            return False
    
    def close(self) -> None:
        """Close video file."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
            logger.info(f"Closed video: {self._path.name}")
    
    def read_frame(self) -> Optional[CaptureFrame]:
        """Read next frame from video."""
        if not self.is_open:
            return None
        
        ret, bgr = self._cap.read()
        if not ret:
            return None
        
        # Convert BGR to RGB
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        
        # Calculate timestamp from frame index and FPS
        timestamp = self._frame_index / self._fps if self._fps else 0.0
        
        frame = CaptureFrame(
            rgb=rgb,
            timestamp=timestamp,
            frame_index=self._frame_index,
            intrinsics=self._intrinsics,
        )
        
        self._frame_index += 1
        return frame
    
    def seek(self, frame_index: int) -> bool:
        """Seek to specific frame."""
        if not self.is_open:
            return False
        
        if frame_index < 0 or (self._total_frames and frame_index >= self._total_frames):
            return False
        
        self._cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
        self._frame_index = frame_index
        return True
    
    def seek_time(self, time_seconds: float) -> bool:
        """Seek to specific time in seconds."""
        if not self.is_open or not self._fps:
            return False
        
        frame_index = int(time_seconds * self._fps)
        return self.seek(frame_index)
    
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        """Get estimated camera intrinsics."""
        return self._intrinsics
    
    @staticmethod
    def is_supported_file(path: Path | str) -> bool:
        """Check if file is a supported video format."""
        return Path(path).suffix.lower() in VideoFileCapture.SUPPORTED_EXTENSIONS


def find_video_files(folder: Path | str, recursive: bool = False) -> List[Path]:
    """
    Find all video files in a folder.
    
    Args:
        folder: Folder to search
        recursive: Search subdirectories
        
    Returns:
        List of video file paths
    """
    folder = Path(folder)
    pattern = "**/*" if recursive else "*"
    
    videos = []
    for ext in VideoFileCapture.SUPPORTED_EXTENSIONS:
        videos.extend(folder.glob(f"{pattern}{ext}"))
        videos.extend(folder.glob(f"{pattern}{ext.upper()}"))
    
    return sorted(videos)

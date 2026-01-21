"""
Webcam capture source using OpenCV.
"""

from typing import Optional, Tuple
import time
import cv2
import numpy as np
from loguru import logger

from .base import (
    CaptureSource,
    CaptureFrame,
    CaptureSourceType,
    CameraIntrinsics,
)


class WebcamCapture(CaptureSource):
    """
    Capture from system webcam using OpenCV.
    
    Example:
        with WebcamCapture(device_id=0, resolution=(1920, 1080)) as cam:
            for frame in cam:
                process(frame.rgb)
    """
    
    def __init__(
        self,
        device_id: int = 0,
        resolution: Optional[Tuple[int, int]] = None,
        fps: Optional[int] = None,
        auto_exposure: bool = True,
    ):
        """
        Initialize webcam capture.
        
        Args:
            device_id: Camera device index (0 for first camera)
            resolution: Desired (width, height), or None for default
            fps: Desired FPS, or None for default
            auto_exposure: Enable auto exposure
        """
        self._device_id = device_id
        self._target_resolution = resolution
        self._target_fps = fps
        self._auto_exposure = auto_exposure
        
        self._cap: Optional[cv2.VideoCapture] = None
        self._frame_index = 0
        self._intrinsics: Optional[CameraIntrinsics] = None
        self._actual_fps: Optional[float] = None
    
    @property
    def source_type(self) -> CaptureSourceType:
        return CaptureSourceType.WEBCAM
    
    @property
    def has_depth(self) -> bool:
        return False
    
    @property
    def is_open(self) -> bool:
        return self._cap is not None and self._cap.isOpened()
    
    @property
    def fps(self) -> Optional[float]:
        return self._actual_fps
    
    def open(self) -> bool:
        """Open webcam connection."""
        try:
            # Use V4L2 backend on Linux for better performance
            self._cap = cv2.VideoCapture(self._device_id, cv2.CAP_V4L2)
            
            if not self._cap.isOpened():
                # Fallback to default backend
                self._cap = cv2.VideoCapture(self._device_id)
            
            if not self._cap.isOpened():
                logger.error(f"Failed to open webcam {self._device_id}")
                return False
            
            # Set resolution if specified
            if self._target_resolution:
                self._cap.set(cv2.CAP_PROP_FRAME_WIDTH, self._target_resolution[0])
                self._cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self._target_resolution[1])
            
            # Set FPS if specified
            if self._target_fps:
                self._cap.set(cv2.CAP_PROP_FPS, self._target_fps)
            
            # Configure auto exposure
            if self._auto_exposure:
                self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 3)  # Auto mode
            else:
                self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)  # Manual mode
            
            # Read actual settings
            width = int(self._cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            height = int(self._cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self._actual_fps = self._cap.get(cv2.CAP_PROP_FPS)
            
            # Estimate intrinsics (no actual calibration)
            self._intrinsics = CameraIntrinsics.estimate_from_resolution(width, height)
            
            self._frame_index = 0
            
            logger.info(
                f"Opened webcam {self._device_id}: "
                f"{width}x{height} @ {self._actual_fps:.1f} FPS"
            )
            return True
            
        except Exception as e:
            logger.error(f"Error opening webcam: {e}")
            return False
    
    def close(self) -> None:
        """Close webcam connection."""
        if self._cap is not None:
            self._cap.release()
            self._cap = None
            logger.info(f"Closed webcam {self._device_id}")
    
    def read_frame(self) -> Optional[CaptureFrame]:
        """Read next frame from webcam."""
        if not self.is_open:
            return None
        
        ret, bgr = self._cap.read()
        if not ret:
            return None
        
        # Convert BGR to RGB
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        
        frame = CaptureFrame(
            rgb=rgb,
            timestamp=time.time(),
            frame_index=self._frame_index,
            intrinsics=self._intrinsics,
        )
        
        self._frame_index += 1
        return frame
    
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        """Get estimated camera intrinsics."""
        return self._intrinsics
    
    def set_exposure(self, value: float) -> bool:
        """
        Set manual exposure value.
        
        Args:
            value: Exposure value (camera-dependent range)
            
        Returns:
            True if successful
        """
        if not self.is_open:
            return False
        
        self._cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)  # Manual mode
        return self._cap.set(cv2.CAP_PROP_EXPOSURE, value)
    
    def set_focus(self, value: float) -> bool:
        """
        Set manual focus value.
        
        Args:
            value: Focus value (camera-dependent range)
            
        Returns:
            True if successful
        """
        if not self.is_open:
            return False
        
        self._cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)  # Manual mode
        return self._cap.set(cv2.CAP_PROP_FOCUS, value)
    
    def enable_autofocus(self) -> bool:
        """Enable autofocus."""
        if not self.is_open:
            return False
        return self._cap.set(cv2.CAP_PROP_AUTOFOCUS, 1)

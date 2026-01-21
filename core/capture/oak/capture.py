"""
OAK-D capture source implementation for depthai 2.x API.

Provides RGB and RGB+D capture from OAK-D series devices.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional
import time
import numpy as np
from numpy.typing import NDArray
from loguru import logger

import depthai as dai

from ..base import (
    CaptureSource,
    CaptureSourceType,
    CaptureFrame,
    CameraIntrinsics,
)
from .device import OakDeviceInfo, OakDeviceType, enumerate_oak_devices
from .calibration import OakCalibration


class OakCaptureMode(str, Enum):
    """OAK capture modes."""
    RGB_ONLY = "rgb_only"  # Just RGB camera
    RGBD = "rgbd"  # RGB + aligned depth


@dataclass
class OakCaptureConfig:
    """Configuration for OAK capture."""
    mode: OakCaptureMode = OakCaptureMode.RGBD
    rgb_resolution: dai.ColorCameraProperties.SensorResolution = (
        dai.ColorCameraProperties.SensorResolution.THE_1080_P
    )
    rgb_fps: int = 30
    mono_resolution: dai.MonoCameraProperties.SensorResolution = (
        dai.MonoCameraProperties.SensorResolution.THE_400_P
    )
    depth_align_to_rgb: bool = True
    median_filter: dai.MedianFilter = dai.MedianFilter.KERNEL_7x7
    extended_disparity: bool = False
    subpixel: bool = True
    lr_check: bool = True


class OakCapture(CaptureSource):
    """
    OAK-D capture source for depthai 2.x API.
    
    Supports both RGB-only and RGB+D modes.
    """
    
    def __init__(
        self,
        device_id: Optional[str] = None,
        config: Optional[OakCaptureConfig] = None,
    ):
        self._device_id = device_id
        self._config = config or OakCaptureConfig()
        
        self._device: Optional[dai.Device] = None
        self._device_info: Optional[OakDeviceInfo] = None
        self._pipeline: Optional[dai.Pipeline] = None
        
        # Output queues
        self._rgb_queue = None
        self._depth_queue = None
        
        # State
        self._is_open = False
        self._frame_index = 0
        self._rgb_intrinsics: Optional[CameraIntrinsics] = None
    
    @property
    def source_type(self) -> CaptureSourceType:
        if self._config.mode == OakCaptureMode.RGB_ONLY:
            return CaptureSourceType.OAK_RGB
        return CaptureSourceType.OAK_RGBD
    
    @property
    def has_depth(self) -> bool:
        return self._config.mode == OakCaptureMode.RGBD
    
    @property
    def is_open(self) -> bool:
        return self._is_open
    
    @property
    def fps(self) -> Optional[float]:
        return float(self._config.rgb_fps)
    
    @property
    def device_info(self) -> Optional[OakDeviceInfo]:
        return self._device_info
    
    def open(self) -> bool:
        """Open connection to OAK device and start pipeline."""
        if self._is_open:
            return True
        
        try:
            # Build pipeline first
            self._pipeline = self._build_pipeline()
            
            # Find device
            device_infos = dai.Device.getAllAvailableDevices()
            if not device_infos:
                logger.error("No OAK devices found")
                return False
            
            # Find matching device or use first
            target_info = None
            for info in device_infos:
                mxid = info.getMxId()
                if self._device_id is None or mxid == self._device_id:
                    target_info = info
                    break
            
            if target_info is None:
                logger.error(f"Device {self._device_id} not found")
                return False
            
            mxid = target_info.getMxId()
            logger.info(f"Connecting to OAK device: {mxid}")
            
            # Connect with pipeline (depthai 2.x style)
            self._device = dai.Device(self._pipeline, target_info)
            
            # Store device info
            self._device_info = OakDeviceInfo(
                mxid=mxid,
                name=f"OAK-D ({mxid[:8]})",
                device_type=OakDeviceType.OAK_D,
                state="connected",
            )
            
            # Get output queues
            self._rgb_queue = self._device.getOutputQueue(
                name="rgb", maxSize=4, blocking=False
            )
            
            if self._config.mode == OakCaptureMode.RGBD:
                self._depth_queue = self._device.getOutputQueue(
                    name="depth", maxSize=4, blocking=False
                )
            
            # Read calibration
            try:
                calib_data = self._device.readCalibration()
                self._calibration = OakCalibration(calib_data)
                self._update_intrinsics()
            except Exception as e:
                logger.warning(f"Could not read calibration: {e}")
            
            self._is_open = True
            self._frame_index = 0
            
            logger.info(f"OAK capture opened: {self._device_info.name} ({self._config.mode.value})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to open OAK capture: {e}")
            self.close()
            return False
    
    def close(self) -> None:
        """Close device connection."""
        if self._device:
            try:
                self._device.close()
            except:
                pass
            self._device = None
        
        self._pipeline = None
        self._rgb_queue = None
        self._depth_queue = None
        self._is_open = False
        
        logger.info("OAK capture closed")
    
    def read_frame(self) -> Optional[CaptureFrame]:
        """Read next frame from device."""
        if not self._is_open or not self._rgb_queue:
            return None
        
        try:
            # Get RGB frame
            rgb_data = self._rgb_queue.get()
            if rgb_data is None:
                return None
            
            rgb_frame = rgb_data.getCvFrame()
            timestamp = rgb_data.getTimestamp().total_seconds()
            
            # Convert BGR to RGB
            import cv2
            rgb_frame = cv2.cvtColor(rgb_frame, cv2.COLOR_BGR2RGB)
            
            # Get depth frame if in RGBD mode
            depth_frame = None
            if self._config.mode == OakCaptureMode.RGBD and self._depth_queue:
                depth_data = self._depth_queue.tryGet()
                if depth_data is not None:
                    depth_frame = depth_data.getFrame()
            
            frame = CaptureFrame(
                rgb=rgb_frame,
                timestamp=timestamp,
                frame_index=self._frame_index,
                depth=depth_frame,
                intrinsics=self._rgb_intrinsics,
            )
            
            self._frame_index += 1
            return frame
            
        except Exception as e:
            logger.warning(f"Error reading frame: {e}")
            return None
    
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        return self._rgb_intrinsics
    
    def _build_pipeline(self) -> dai.Pipeline:
        """Build DepthAI 2.x pipeline."""
        pipeline = dai.Pipeline()
        
        # RGB camera
        cam_rgb = pipeline.create(dai.node.ColorCamera)
        cam_rgb.setResolution(self._config.rgb_resolution)
        cam_rgb.setInterleaved(False)
        cam_rgb.setColorOrder(dai.ColorCameraProperties.ColorOrder.BGR)
        cam_rgb.setFps(self._config.rgb_fps)
        
        # RGB output via XLinkOut
        xout_rgb = pipeline.create(dai.node.XLinkOut)
        xout_rgb.setStreamName("rgb")
        cam_rgb.video.link(xout_rgb.input)
        
        if self._config.mode == OakCaptureMode.RGBD:
            # Left mono camera
            mono_left = pipeline.create(dai.node.MonoCamera)
            mono_left.setResolution(self._config.mono_resolution)
            mono_left.setBoardSocket(dai.CameraBoardSocket.LEFT)
            mono_left.setFps(self._config.rgb_fps)
            
            # Right mono camera
            mono_right = pipeline.create(dai.node.MonoCamera)
            mono_right.setResolution(self._config.mono_resolution)
            mono_right.setBoardSocket(dai.CameraBoardSocket.RIGHT)
            mono_right.setFps(self._config.rgb_fps)
            
            # Stereo depth
            stereo = pipeline.create(dai.node.StereoDepth)
            stereo.setDefaultProfilePreset(dai.node.StereoDepth.PresetMode.HIGH_DENSITY)
            stereo.initialConfig.setMedianFilter(self._config.median_filter)
            stereo.setLeftRightCheck(self._config.lr_check)
            stereo.setExtendedDisparity(self._config.extended_disparity)
            stereo.setSubpixel(self._config.subpixel)
            
            if self._config.depth_align_to_rgb:
                stereo.setDepthAlign(dai.CameraBoardSocket.RGB)
            
            # Link mono cameras to stereo
            mono_left.out.link(stereo.left)
            mono_right.out.link(stereo.right)
            
            # Depth output via XLinkOut
            xout_depth = pipeline.create(dai.node.XLinkOut)
            xout_depth.setStreamName("depth")
            stereo.depth.link(xout_depth.input)
        
        return pipeline
    
    def _update_intrinsics(self) -> None:
        """Update intrinsics from calibration."""
        # Use estimate for now
        if self._config.rgb_resolution == dai.ColorCameraProperties.SensorResolution.THE_1080_P:
            w, h = 1920, 1080
        elif self._config.rgb_resolution == dai.ColorCameraProperties.SensorResolution.THE_4_K:
            w, h = 3840, 2160
        else:
            w, h = 1280, 720
        
        self._rgb_intrinsics = CameraIntrinsics.estimate_from_resolution(w, h)

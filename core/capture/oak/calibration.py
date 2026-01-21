"""
OAK-D calibration data wrapper.

Reads and provides access to camera intrinsics, extrinsics, and stereo calibration.
"""

from dataclasses import dataclass
from typing import Optional, Tuple
import numpy as np
from numpy.typing import NDArray
from loguru import logger

import depthai as dai

from ..base import CameraIntrinsics


@dataclass
class StereoExtrinsics:
    """Stereo camera extrinsic parameters (right relative to left)."""
    rotation: NDArray[np.float64]  # 3x3 rotation matrix
    translation: NDArray[np.float64]  # 3x1 translation vector (meters)
    baseline: float  # Stereo baseline in meters
    
    @property
    def transform_matrix(self) -> NDArray[np.float64]:
        """Return 4x4 transformation matrix."""
        T = np.eye(4, dtype=np.float64)
        T[:3, :3] = self.rotation
        T[:3, 3] = self.translation.flatten()
        return T


@dataclass
class OakCalibration:
    """
    Complete OAK device calibration data.
    
    Contains intrinsics for RGB and stereo cameras, plus stereo extrinsics.
    """
    # RGB camera intrinsics
    rgb_intrinsics: CameraIntrinsics
    
    # Stereo (mono) camera intrinsics
    left_intrinsics: CameraIntrinsics
    right_intrinsics: CameraIntrinsics
    
    # Stereo extrinsics
    stereo_extrinsics: StereoExtrinsics
    
    # RGB to left camera extrinsics (for depth alignment)
    rgb_to_left_rotation: NDArray[np.float64]
    rgb_to_left_translation: NDArray[np.float64]
    
    @classmethod
    def from_device_calibration(cls, calib: dai.CalibrationHandler) -> "OakCalibration":
        """
        Create OakCalibration from a DepthAI CalibrationHandler.
        
        Args:
            calib: CalibrationHandler from device.readCalibration()
            
        Returns:
            OakCalibration instance
        """
        # Get RGB intrinsics
        rgb_intrinsics = cls._extract_intrinsics(
            calib, 
            dai.CameraBoardSocket.CAM_A,  # RGB is usually CAM_A
            resolution_hint=(1920, 1080)
        )
        
        # Get left mono intrinsics
        left_intrinsics = cls._extract_intrinsics(
            calib,
            dai.CameraBoardSocket.CAM_B,  # Left mono is usually CAM_B
            resolution_hint=(640, 400)
        )
        
        # Get right mono intrinsics
        right_intrinsics = cls._extract_intrinsics(
            calib,
            dai.CameraBoardSocket.CAM_C,  # Right mono is usually CAM_C
            resolution_hint=(640, 400)
        )
        
        # Get stereo extrinsics (right relative to left)
        stereo_extrinsics = cls._extract_stereo_extrinsics(calib)
        
        # Get RGB to left camera transform
        rgb_to_left_rotation, rgb_to_left_translation = cls._extract_extrinsics(
            calib,
            dai.CameraBoardSocket.CAM_A,
            dai.CameraBoardSocket.CAM_B
        )
        
        return cls(
            rgb_intrinsics=rgb_intrinsics,
            left_intrinsics=left_intrinsics,
            right_intrinsics=right_intrinsics,
            stereo_extrinsics=stereo_extrinsics,
            rgb_to_left_rotation=rgb_to_left_rotation,
            rgb_to_left_translation=rgb_to_left_translation,
        )
    
    @staticmethod
    def _extract_intrinsics(
        calib: dai.CalibrationHandler,
        socket: dai.CameraBoardSocket,
        resolution_hint: Tuple[int, int] = (1920, 1080),
    ) -> CameraIntrinsics:
        """Extract intrinsics for a camera socket."""
        try:
            # Get intrinsic matrix for resolution
            width, height = resolution_hint
            intrinsic_matrix = calib.getCameraIntrinsics(socket, width, height)
            
            # Extract parameters from 3x3 matrix
            fx = intrinsic_matrix[0][0]
            fy = intrinsic_matrix[1][1]
            cx = intrinsic_matrix[0][2]
            cy = intrinsic_matrix[1][2]
            
            # Get distortion coefficients
            distortion = tuple(calib.getDistortionCoefficients(socket))
            
            return CameraIntrinsics(
                width=width,
                height=height,
                fx=fx,
                fy=fy,
                cx=cx,
                cy=cy,
                distortion=distortion if any(d != 0 for d in distortion) else None,
            )
        except Exception as e:
            logger.warning(f"Failed to get intrinsics for {socket}: {e}")
            # Return estimated intrinsics as fallback
            return CameraIntrinsics.estimate_from_resolution(
                resolution_hint[0], resolution_hint[1]
            )
    
    @staticmethod
    def _extract_stereo_extrinsics(calib: dai.CalibrationHandler) -> StereoExtrinsics:
        """Extract stereo camera extrinsics."""
        try:
            # Get rotation and translation from right to left
            extrinsics = calib.getCameraExtrinsics(
                dai.CameraBoardSocket.CAM_C,  # Right
                dai.CameraBoardSocket.CAM_B,  # Left
            )
            
            # extrinsics is 4x4 transformation matrix
            rotation = np.array(extrinsics)[:3, :3]
            translation = np.array(extrinsics)[:3, 3]
            
            # Baseline is magnitude of translation (in meters, DepthAI returns cm)
            baseline = np.linalg.norm(translation) / 100.0  # Convert cm to m
            translation = translation / 100.0  # Convert cm to m
            
            return StereoExtrinsics(
                rotation=rotation,
                translation=translation,
                baseline=baseline,
            )
        except Exception as e:
            logger.warning(f"Failed to get stereo extrinsics: {e}")
            # Return reasonable defaults for OAK-D Pro (~7.5cm baseline)
            return StereoExtrinsics(
                rotation=np.eye(3, dtype=np.float64),
                translation=np.array([0.075, 0, 0], dtype=np.float64),
                baseline=0.075,
            )
    
    @staticmethod
    def _extract_extrinsics(
        calib: dai.CalibrationHandler,
        from_socket: dai.CameraBoardSocket,
        to_socket: dai.CameraBoardSocket,
    ) -> Tuple[NDArray[np.float64], NDArray[np.float64]]:
        """Extract extrinsics between two cameras."""
        try:
            extrinsics = calib.getCameraExtrinsics(from_socket, to_socket)
            rotation = np.array(extrinsics)[:3, :3]
            translation = np.array(extrinsics)[:3, 3] / 100.0  # cm to m
            return rotation, translation
        except Exception as e:
            logger.warning(f"Failed to get extrinsics {from_socket}->{to_socket}: {e}")
            return np.eye(3, dtype=np.float64), np.zeros(3, dtype=np.float64)
    
    def get_depth_intrinsics(self, width: int, height: int) -> CameraIntrinsics:
        """
        Get intrinsics for depth map at specified resolution.
        
        Depth is computed from stereo, so uses left camera intrinsics
        scaled to the requested resolution.
        """
        # Scale left intrinsics to requested resolution
        scale_x = width / self.left_intrinsics.width
        scale_y = height / self.left_intrinsics.height
        
        return CameraIntrinsics(
            width=width,
            height=height,
            fx=self.left_intrinsics.fx * scale_x,
            fy=self.left_intrinsics.fy * scale_y,
            cx=self.left_intrinsics.cx * scale_x,
            cy=self.left_intrinsics.cy * scale_y,
            distortion=self.left_intrinsics.distortion,
        )
    
    def get_rgb_intrinsics(self, width: int, height: int) -> CameraIntrinsics:
        """Get intrinsics for RGB at specified resolution."""
        scale_x = width / self.rgb_intrinsics.width
        scale_y = height / self.rgb_intrinsics.height
        
        return CameraIntrinsics(
            width=width,
            height=height,
            fx=self.rgb_intrinsics.fx * scale_x,
            fy=self.rgb_intrinsics.fy * scale_y,
            cx=self.rgb_intrinsics.cx * scale_x,
            cy=self.rgb_intrinsics.cy * scale_y,
            distortion=self.rgb_intrinsics.distortion,
        )

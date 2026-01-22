"""
Tracking type definitions.

Core data structures for 6-DoF pose tracking and SLAM mapping.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List
import numpy as np
from numpy.typing import NDArray

from core.capture.base import CameraIntrinsics


class TrackingStatus(str, Enum):
    """Status of the tracking system."""
    INITIALIZING = "initializing"
    TRACKING = "tracking"
    LOST = "lost"
    NOT_STARTED = "not_started"


@dataclass
class CameraPose:
    """
    6-DoF camera pose in world coordinates.
    
    The pose represents the transformation from camera coordinates to world coordinates.
    Position is in meters, orientation is a unit quaternion.
    """
    timestamp: float
    position: NDArray[np.float64]      # (3,) - x, y, z in meters
    orientation: NDArray[np.float64]   # (4,) - quaternion (w, x, y, z)
    
    # Optional velocity for motion prediction
    velocity: Optional[NDArray[np.float64]] = None  # (3,) - m/s
    angular_velocity: Optional[NDArray[np.float64]] = None  # (3,) - rad/s
    
    # Quality metrics
    tracking_status: TrackingStatus = TrackingStatus.TRACKING
    confidence: float = 1.0
    
    def to_matrix(self) -> NDArray[np.float64]:
        """
        Convert pose to 4x4 transformation matrix (camera-to-world).
        
        Returns:
            4x4 homogeneous transformation matrix
        """
        # Extract quaternion components (w, x, y, z)
        w, x, y, z = self.orientation
        
        # Build rotation matrix from quaternion
        R = np.array([
            [1 - 2*y*y - 2*z*z, 2*x*y - 2*z*w, 2*x*z + 2*y*w],
            [2*x*y + 2*z*w, 1 - 2*x*x - 2*z*z, 2*y*z - 2*x*w],
            [2*x*z - 2*y*w, 2*y*z + 2*x*w, 1 - 2*x*x - 2*y*y],
        ], dtype=np.float64)
        
        # Build 4x4 matrix
        T = np.eye(4, dtype=np.float64)
        T[:3, :3] = R
        T[:3, 3] = self.position
        
        return T
    
    def to_inverse_matrix(self) -> NDArray[np.float64]:
        """
        Get world-to-camera transformation matrix.
        
        Returns:
            4x4 homogeneous transformation matrix (inverse of to_matrix)
        """
        T = self.to_matrix()
        return np.linalg.inv(T)
    
    @classmethod
    def from_matrix(cls, matrix: NDArray[np.float64], timestamp: float = 0.0) -> "CameraPose":
        """
        Create CameraPose from 4x4 transformation matrix.
        
        Args:
            matrix: 4x4 camera-to-world transformation matrix
            timestamp: Pose timestamp
            
        Returns:
            CameraPose instance
        """
        # Extract position
        position = matrix[:3, 3].copy()
        
        # Extract rotation matrix and convert to quaternion
        R = matrix[:3, :3]
        orientation = cls._rotation_matrix_to_quaternion(R)
        
        return cls(
            timestamp=timestamp,
            position=position,
            orientation=orientation,
        )
    
    @staticmethod
    def _rotation_matrix_to_quaternion(R: NDArray[np.float64]) -> NDArray[np.float64]:
        """Convert 3x3 rotation matrix to quaternion (w, x, y, z)."""
        trace = np.trace(R)
        
        if trace > 0:
            s = 0.5 / np.sqrt(trace + 1.0)
            w = 0.25 / s
            x = (R[2, 1] - R[1, 2]) * s
            y = (R[0, 2] - R[2, 0]) * s
            z = (R[1, 0] - R[0, 1]) * s
        elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
            s = 2.0 * np.sqrt(1.0 + R[0, 0] - R[1, 1] - R[2, 2])
            w = (R[2, 1] - R[1, 2]) / s
            x = 0.25 * s
            y = (R[0, 1] + R[1, 0]) / s
            z = (R[0, 2] + R[2, 0]) / s
        elif R[1, 1] > R[2, 2]:
            s = 2.0 * np.sqrt(1.0 + R[1, 1] - R[0, 0] - R[2, 2])
            w = (R[0, 2] - R[2, 0]) / s
            x = (R[0, 1] + R[1, 0]) / s
            y = 0.25 * s
            z = (R[1, 2] + R[2, 1]) / s
        else:
            s = 2.0 * np.sqrt(1.0 + R[2, 2] - R[0, 0] - R[1, 1])
            w = (R[1, 0] - R[0, 1]) / s
            x = (R[0, 2] + R[2, 0]) / s
            y = (R[1, 2] + R[2, 1]) / s
            z = 0.25 * s
        
        return np.array([w, x, y, z], dtype=np.float64)
    
    @classmethod
    def from_spectacular(cls, vio_output) -> "CameraPose":
        """
        Create CameraPose from Spectacular AI VioOutput.
        
        Args:
            vio_output: spectacularAI.VioOutput object
            
        Returns:
            CameraPose instance
        """
        pose = vio_output.pose
        
        # Position
        position = np.array([
            pose.position.x,
            pose.position.y,
            pose.position.z,
        ], dtype=np.float64)
        
        # Orientation (quaternion w, x, y, z)
        orientation = np.array([
            pose.orientation.w,
            pose.orientation.x,
            pose.orientation.y,
            pose.orientation.z,
        ], dtype=np.float64)
        
        # Velocity if available
        velocity = None
        if hasattr(vio_output, 'velocity') and vio_output.velocity is not None:
            velocity = np.array([
                vio_output.velocity.x,
                vio_output.velocity.y,
                vio_output.velocity.z,
            ], dtype=np.float64)
        
        # Angular velocity if available
        angular_velocity = None
        if hasattr(vio_output, 'angularVelocity') and vio_output.angularVelocity is not None:
            angular_velocity = np.array([
                vio_output.angularVelocity.x,
                vio_output.angularVelocity.y,
                vio_output.angularVelocity.z,
            ], dtype=np.float64)
        
        # Determine tracking status
        status = TrackingStatus.TRACKING
        if hasattr(vio_output, 'status'):
            status_str = str(vio_output.status).lower()
            if 'lost' in status_str:
                status = TrackingStatus.LOST
            elif 'init' in status_str:
                status = TrackingStatus.INITIALIZING
        
        return cls(
            timestamp=pose.time,
            position=position,
            orientation=orientation,
            velocity=velocity,
            angular_velocity=angular_velocity,
            tracking_status=status,
        )
    
    def distance_to(self, other: "CameraPose") -> float:
        """Calculate Euclidean distance to another pose."""
        return float(np.linalg.norm(self.position - other.position))
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "timestamp": self.timestamp,
            "position": self.position.tolist(),
            "orientation": self.orientation.tolist(),
            "velocity": self.velocity.tolist() if self.velocity is not None else None,
            "angular_velocity": self.angular_velocity.tolist() if self.angular_velocity is not None else None,
            "tracking_status": self.tracking_status.value,
            "confidence": self.confidence,
        }


@dataclass
class TrackedFrame:
    """
    A captured frame with associated 6-DoF pose.
    
    Contains RGB image, optional depth, camera pose, and intrinsics.
    """
    frame_index: int
    timestamp: float
    rgb: NDArray[np.uint8]              # (H, W, 3) RGB image
    depth: Optional[NDArray] = None     # (H, W) depth in meters
    pose: Optional[CameraPose] = None
    intrinsics: Optional[CameraIntrinsics] = None
    
    # Quality metrics for keyframe selection
    sharpness: Optional[float] = None
    motion_blur: Optional[float] = None
    brightness: Optional[float] = None
    
    @property
    def has_depth(self) -> bool:
        """Whether this frame has depth data."""
        return self.depth is not None
    
    @property
    def has_pose(self) -> bool:
        """Whether this frame has a valid pose."""
        return self.pose is not None and self.pose.tracking_status == TrackingStatus.TRACKING
    
    @property
    def width(self) -> int:
        """Image width."""
        return self.rgb.shape[1]
    
    @property
    def height(self) -> int:
        """Image height."""
        return self.rgb.shape[0]
    
    def compute_sharpness(self) -> float:
        """
        Compute image sharpness using Laplacian variance.
        Higher values indicate sharper images.
        """
        import cv2
        gray = cv2.cvtColor(self.rgb, cv2.COLOR_RGB2GRAY)
        laplacian = cv2.Laplacian(gray, cv2.CV_64F)
        self.sharpness = float(laplacian.var())
        return self.sharpness
    
    def compute_brightness(self) -> float:
        """Compute average brightness of the image."""
        self.brightness = float(np.mean(self.rgb))
        return self.brightness


@dataclass
class KeyframeData:
    """
    A keyframe selected for reconstruction.
    
    Contains the tracked frame plus additional SLAM data like
    local point cloud and feature matches.
    """
    id: int
    frame: TrackedFrame
    
    # Point cloud in camera coordinates
    point_cloud: Optional[NDArray[np.float32]] = None  # (N, 3) positions
    point_colors: Optional[NDArray[np.uint8]] = None   # (N, 3) RGB colors
    point_normals: Optional[NDArray[np.float32]] = None  # (N, 3) normals
    
    # Sparse features for matching
    features_2d: Optional[NDArray[np.float32]] = None  # (M, 2) pixel coords
    features_3d: Optional[NDArray[np.float32]] = None  # (M, 3) world coords
    feature_ids: Optional[NDArray[np.int64]] = None    # (M,) global feature IDs
    
    @property
    def has_point_cloud(self) -> bool:
        """Whether this keyframe has a point cloud."""
        return self.point_cloud is not None and len(self.point_cloud) > 0
    
    @property
    def point_count(self) -> int:
        """Number of points in the point cloud."""
        return len(self.point_cloud) if self.point_cloud is not None else 0
    
    @property
    def feature_count(self) -> int:
        """Number of sparse features."""
        return len(self.features_2d) if self.features_2d is not None else 0
    
    def get_world_point_cloud(self) -> Optional[NDArray[np.float32]]:
        """
        Transform point cloud from camera to world coordinates.
        
        Returns:
            Point cloud in world coordinates, or None if no data
        """
        if self.point_cloud is None or self.frame.pose is None:
            return None
        
        # Get camera-to-world transform
        T = self.frame.pose.to_matrix()
        
        # Transform points (N, 3) -> (N, 4) homogeneous -> transform -> (N, 3)
        points_h = np.hstack([
            self.point_cloud,
            np.ones((len(self.point_cloud), 1), dtype=np.float32)
        ])
        points_world = (T @ points_h.T).T[:, :3]
        
        return points_world.astype(np.float32)


@dataclass
class MapUpdate:
    """
    Update from the SLAM mapping system.
    
    Contains IDs of updated keyframes and map points,
    used for incremental map visualization.
    """
    keyframe_ids: List[int] = field(default_factory=list)
    map_point_ids: List[int] = field(default_factory=list)
    is_final: bool = False
    loop_closure_detected: bool = False
    
    @property
    def has_updates(self) -> bool:
        """Whether this update contains any changes."""
        return len(self.keyframe_ids) > 0 or len(self.map_point_ids) > 0

"""
Abstract tracking provider interface.

Defines the contract for 6-DoF pose tracking implementations.
"""

from abc import ABC, abstractmethod
from typing import Optional, Callable, Dict, Any
from pathlib import Path

from .types import CameraPose, TrackedFrame, KeyframeData, MapUpdate, TrackingStatus


# Callback type definitions
FrameCallback = Callable[[TrackedFrame], None]
KeyframeCallback = Callable[[KeyframeData], None]
MapCallback = Callable[[MapUpdate], None]
PoseCallback = Callable[[CameraPose], None]


class TrackingProvider(ABC):
    """
    Abstract interface for 6-DoF pose tracking.
    
    Implementations provide real-time camera pose estimation using
    Visual-Inertial Odometry (VIO) and optionally SLAM for loop closure.
    
    Implementations:
    - SpectacularPipeline: Spectacular AI SDK for OAK-D cameras
    """
    
    def __init__(self):
        self._frame_callback: Optional[FrameCallback] = None
        self._keyframe_callback: Optional[KeyframeCallback] = None
        self._map_callback: Optional[MapCallback] = None
        self._pose_callback: Optional[PoseCallback] = None
        self._status: TrackingStatus = TrackingStatus.NOT_STARTED
    
    # -------------------------------------------------------------------------
    # Abstract methods - must be implemented by subclasses
    # -------------------------------------------------------------------------
    
    @abstractmethod
    def start(self, device_id: Optional[str] = None) -> bool:
        """
        Start tracking session.
        
        Args:
            device_id: Optional device identifier (e.g., OAK-D MxId)
            
        Returns:
            True if started successfully
        """
        pass
    
    @abstractmethod
    def stop(self) -> None:
        """Stop tracking session and release resources."""
        pass
    
    @abstractmethod
    def get_pose(self) -> Optional[CameraPose]:
        """
        Get the current camera pose.
        
        Returns:
            Current pose, or None if not available
        """
        pass
    
    @abstractmethod
    def get_frame(self) -> Optional[TrackedFrame]:
        """
        Get the current frame with pose.
        
        This is a blocking call that waits for the next frame.
        
        Returns:
            TrackedFrame with RGB, optional depth, and pose
        """
        pass
    
    @property
    @abstractmethod
    def is_running(self) -> bool:
        """Whether tracking session is active."""
        pass
    
    @property
    @abstractmethod
    def has_slam(self) -> bool:
        """Whether SLAM (loop closure) is enabled."""
        pass
    
    @property
    @abstractmethod
    def has_depth(self) -> bool:
        """Whether depth data is available."""
        pass
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @property
    def status(self) -> TrackingStatus:
        """Current tracking status."""
        return self._status
    
    @property
    def is_tracking(self) -> bool:
        """Whether currently tracking successfully."""
        return self._status == TrackingStatus.TRACKING
    
    @property
    def is_lost(self) -> bool:
        """Whether tracking has been lost."""
        return self._status == TrackingStatus.LOST
    
    # -------------------------------------------------------------------------
    # Callbacks
    # -------------------------------------------------------------------------
    
    def set_frame_callback(self, callback: Optional[FrameCallback]) -> None:
        """
        Set callback for new tracked frames.
        
        The callback is invoked for every frame with a pose.
        
        Args:
            callback: Function(TrackedFrame) -> None, or None to clear
        """
        self._frame_callback = callback
    
    def set_keyframe_callback(self, callback: Optional[KeyframeCallback]) -> None:
        """
        Set callback for new SLAM keyframes.
        
        The callback is invoked when SLAM selects a new keyframe.
        Only called if SLAM is enabled.
        
        Args:
            callback: Function(KeyframeData) -> None, or None to clear
        """
        self._keyframe_callback = callback
    
    def set_map_callback(self, callback: Optional[MapCallback]) -> None:
        """
        Set callback for map updates.
        
        The callback is invoked when the SLAM map changes (new keyframes,
        new map points, loop closures, etc.).
        
        Args:
            callback: Function(MapUpdate) -> None, or None to clear
        """
        self._map_callback = callback
    
    def set_pose_callback(self, callback: Optional[PoseCallback]) -> None:
        """
        Set callback for pose updates.
        
        The callback is invoked for every new pose estimate, even without
        a full frame. Useful for high-frequency pose updates from IMU.
        
        Args:
            callback: Function(CameraPose) -> None, or None to clear
        """
        self._pose_callback = callback
    
    # -------------------------------------------------------------------------
    # Optional methods - can be overridden by subclasses
    # -------------------------------------------------------------------------
    
    def get_keyframes(self) -> Dict[int, KeyframeData]:
        """
        Get all current keyframes.
        
        Returns:
            Dictionary mapping keyframe ID to KeyframeData
        """
        return {}
    
    def get_map_points(self) -> Dict[int, Any]:
        """
        Get all sparse map points.
        
        Returns:
            Dictionary mapping point ID to 3D position
        """
        return {}
    
    def save_map(self, path: Path) -> bool:
        """
        Save the current SLAM map to disk.
        
        Args:
            path: Output file path
            
        Returns:
            True if saved successfully
        """
        return False
    
    def load_map(self, path: Path) -> bool:
        """
        Load a SLAM map from disk.
        
        Args:
            path: Input file path
            
        Returns:
            True if loaded successfully
        """
        return False
    
    def reset(self) -> None:
        """Reset tracking to initial state."""
        pass
    
    # -------------------------------------------------------------------------
    # Protected helper methods
    # -------------------------------------------------------------------------
    
    def _emit_frame(self, frame: TrackedFrame) -> None:
        """Emit frame to callback if set."""
        if self._frame_callback:
            self._frame_callback(frame)
    
    def _emit_keyframe(self, keyframe: KeyframeData) -> None:
        """Emit keyframe to callback if set."""
        if self._keyframe_callback:
            self._keyframe_callback(keyframe)
    
    def _emit_map_update(self, update: MapUpdate) -> None:
        """Emit map update to callback if set."""
        if self._map_callback:
            self._map_callback(update)
    
    def _emit_pose(self, pose: CameraPose) -> None:
        """Emit pose to callback if set."""
        if self._pose_callback:
            self._pose_callback(pose)
    
    def _set_status(self, status: TrackingStatus) -> None:
        """Update tracking status."""
        self._status = status

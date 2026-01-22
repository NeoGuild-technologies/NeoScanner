"""
Scanning type definitions.

Data structures for scan sessions, configuration, and statistics.
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List
from pathlib import Path
from datetime import datetime


class ScanState(str, Enum):
    """State of a scanning session."""
    IDLE = "idle"                    # Not started
    INITIALIZING = "initializing"    # Starting tracking
    SCANNING = "scanning"            # Actively capturing
    PAUSED = "paused"                # Temporarily stopped
    FINALIZING = "finalizing"        # Processing final data
    COMPLETED = "completed"          # Scan finished successfully
    FAILED = "failed"                # Scan failed with error


@dataclass
class ScanConfig:
    """
    Configuration for a scanning session.
    
    Controls tracking, capture, and point cloud settings.
    """
    # Tracking settings
    use_slam: bool = True
    use_imu: bool = True
    keyframe_every_nth_frame: int = 4   # Capture keyframe candidate every N frames (lower = more keyframes)
    
    # Capture settings
    capture_rgb: bool = True
    capture_depth: bool = True
    save_keyframes: bool = True
    
    # Point cloud settings
    voxel_size: float = 0.005           # 5mm voxel for downsampling
    max_points: int = 10_000_000        # Max points before culling
    depth_min: float = 0.1              # Min depth in meters
    depth_max: float = 3.0              # Max depth in meters
    
    # Keyframe selection (applied after SLAM generates candidates)
    min_keyframe_distance: float = 0.02  # Min movement between keyframes (2cm)
    min_keyframe_rotation: float = 0.1   # Min rotation between keyframes (rad)
    
    # Quality settings
    min_tracking_confidence: float = 0.5
    
    # TSDF mesh reconstruction
    enable_tsdf: bool = True             # Enable real-time TSDF reconstruction
    tsdf_voxel_size: float = 0.005       # TSDF voxel size (5mm default)
    tsdf_sdf_trunc: float = 0.04         # Truncation distance (4cm default)
    tsdf_integrate_every_n_frames: int = 1  # Integrate every Nth frame (1 = all frames)
    
    # Storage
    output_dir: Optional[Path] = None
    save_point_clouds: bool = True
    save_mesh: bool = True               # Save mesh on scan completion


@dataclass
class ScanStats:
    """
    Statistics for a scanning session.
    
    Tracks progress and quality metrics during scanning.
    """
    # Timing
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    # Frame counts
    total_frames: int = 0
    tracked_frames: int = 0
    keyframes: int = 0
    dropped_frames: int = 0
    
    # Point cloud stats
    total_points: int = 0
    points_after_filter: int = 0
    
    # Mesh stats (from TSDF)
    mesh_vertices: int = 0
    mesh_triangles: int = 0
    tsdf_frames_integrated: int = 0
    
    # Tracking quality
    tracking_lost_count: int = 0
    avg_tracking_confidence: float = 1.0
    
    # Coverage (bounding box)
    bounds_min: Optional[List[float]] = None  # [x, y, z]
    bounds_max: Optional[List[float]] = None  # [x, y, z]
    
    @property
    def duration_seconds(self) -> float:
        """Total scan duration in seconds."""
        if self.start_time is None:
            return 0.0
        end = self.end_time or datetime.now()
        return (end - self.start_time).total_seconds()
    
    @property
    def frame_rate(self) -> float:
        """Average frame rate during scan."""
        duration = self.duration_seconds
        if duration <= 0:
            return 0.0
        return self.total_frames / duration
    
    @property
    def tracking_success_rate(self) -> float:
        """Percentage of frames with successful tracking."""
        if self.total_frames == 0:
            return 0.0
        return self.tracked_frames / self.total_frames
    
    @property
    def scan_volume(self) -> float:
        """Approximate volume of scanned area in cubic meters."""
        if self.bounds_min is None or self.bounds_max is None:
            return 0.0
        dx = self.bounds_max[0] - self.bounds_min[0]
        dy = self.bounds_max[1] - self.bounds_min[1]
        dz = self.bounds_max[2] - self.bounds_min[2]
        return dx * dy * dz
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        # Convert numpy floats to Python floats for JSON serialization
        bounds_min = None
        bounds_max = None
        if self.bounds_min is not None:
            bounds_min = [float(x) for x in self.bounds_min]
        if self.bounds_max is not None:
            bounds_max = [float(x) for x in self.bounds_max]
        
        return {
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "duration_seconds": float(self.duration_seconds),
            "total_frames": self.total_frames,
            "tracked_frames": self.tracked_frames,
            "keyframes": self.keyframes,
            "dropped_frames": self.dropped_frames,
            "total_points": self.total_points,
            "points_after_filter": self.points_after_filter,
            "mesh_vertices": self.mesh_vertices,
            "mesh_triangles": self.mesh_triangles,
            "tsdf_frames_integrated": self.tsdf_frames_integrated,
            "tracking_lost_count": self.tracking_lost_count,
            "avg_tracking_confidence": float(self.avg_tracking_confidence),
            "frame_rate": float(self.frame_rate),
            "tracking_success_rate": float(self.tracking_success_rate),
            "scan_volume": float(self.scan_volume),
            "bounds_min": bounds_min,
            "bounds_max": bounds_max,
        }

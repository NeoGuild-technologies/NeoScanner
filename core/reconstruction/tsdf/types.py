"""
TSDF reconstruction type definitions.

Configuration and statistics for TSDF volume integration.
"""

from dataclasses import dataclass, field
from typing import Optional, List, Tuple
from datetime import datetime
import numpy as np
from numpy.typing import NDArray


@dataclass
class TSDFConfig:
    """
    Configuration for TSDF volume integration.
    
    The TSDF (Truncated Signed Distance Function) represents 3D space
    as a voxel grid where each voxel stores the signed distance to
    the nearest surface, truncated to a maximum value.
    """
    # Volume parameters
    voxel_size: float = 0.005  # Voxel size in meters (5mm default)
    sdf_trunc: float = 0.04    # Truncation distance in meters (8x voxel_size typical)
    
    # Volume bounds (auto-expand if None)
    volume_bounds: Optional[Tuple[
        Tuple[float, float, float],  # min (x, y, z)
        Tuple[float, float, float],  # max (x, y, z)
    ]] = None
    
    # For scalable TSDF (no bounds needed)
    use_scalable_volume: bool = True
    block_resolution: int = 16  # Voxels per block for scalable volume
    block_count: int = 40000    # Initial block allocation
    
    # Depth filtering
    depth_min: float = 0.1     # Minimum depth to integrate (meters)
    depth_max: float = 3.0     # Maximum depth to integrate (meters)
    depth_scale: float = 1.0   # Scale factor (1.0 if depth already in meters)
    
    # Integration parameters
    weight_threshold: float = 0.0  # Minimum weight for valid voxels
    max_weight: float = 100.0      # Maximum accumulated weight
    
    # Color integration
    integrate_color: bool = True
    
    # Mesh extraction parameters
    extract_mesh_every_n_frames: int = 0  # 0 = manual extraction only
    mesh_weight_threshold: float = 3.0    # Min weight for mesh vertices
    
    # Post-processing
    remove_small_components: bool = True
    min_component_size: int = 1000  # Minimum vertices in a connected component
    
    def __post_init__(self):
        """Validate and adjust parameters."""
        # Ensure sdf_trunc is reasonable relative to voxel_size
        if self.sdf_trunc < self.voxel_size * 2:
            self.sdf_trunc = self.voxel_size * 4
    
    @classmethod
    def for_quality(cls, quality: str) -> "TSDFConfig":
        """
        Create config for a quality preset.
        
        Args:
            quality: One of "preview", "low", "medium", "high", "ultra"
            
        Returns:
            TSDFConfig with appropriate settings
        """
        presets = {
            "preview": cls(voxel_size=0.01, sdf_trunc=0.08, block_count=20000),
            "low": cls(voxel_size=0.008, sdf_trunc=0.064, block_count=30000),
            "medium": cls(voxel_size=0.005, sdf_trunc=0.04, block_count=40000),
            "high": cls(voxel_size=0.004, sdf_trunc=0.032, block_count=60000),
            "ultra": cls(voxel_size=0.002, sdf_trunc=0.016, block_count=100000),
        }
        return presets.get(quality.lower(), presets["medium"])


@dataclass
class IntegrationResult:
    """Result of integrating a single frame into the TSDF volume."""
    success: bool
    frame_index: int
    timestamp: float
    
    # Metrics
    points_integrated: int = 0
    voxels_updated: int = 0
    integration_time_ms: float = 0.0
    
    # Pose used for integration
    pose_matrix: Optional[NDArray[np.float64]] = None
    
    # Error info
    error_message: Optional[str] = None


@dataclass
class TSDFStats:
    """Statistics for TSDF reconstruction."""
    # Timing
    start_time: Optional[datetime] = None
    last_integration_time: Optional[datetime] = None
    
    # Frame counts
    frames_integrated: int = 0
    frames_skipped: int = 0
    frames_failed: int = 0
    
    # Volume stats
    active_voxels: int = 0
    active_blocks: int = 0  # For scalable volume
    
    # Mesh stats (after extraction)
    mesh_vertices: int = 0
    mesh_triangles: int = 0
    
    # Performance
    total_integration_time_ms: float = 0.0
    last_mesh_extraction_time_ms: float = 0.0
    
    # Bounds
    bounds_min: Optional[List[float]] = None  # [x, y, z]
    bounds_max: Optional[List[float]] = None  # [x, y, z]
    
    @property
    def duration_seconds(self) -> float:
        """Total reconstruction duration."""
        if self.start_time is None:
            return 0.0
        end = self.last_integration_time or datetime.now()
        return (end - self.start_time).total_seconds()
    
    @property
    def avg_integration_time_ms(self) -> float:
        """Average time per frame integration."""
        if self.frames_integrated == 0:
            return 0.0
        return self.total_integration_time_ms / self.frames_integrated
    
    @property
    def integration_fps(self) -> float:
        """Frames per second during integration."""
        avg_ms = self.avg_integration_time_ms
        if avg_ms <= 0:
            return 0.0
        return 1000.0 / avg_ms
    
    @property
    def volume_size(self) -> Optional[List[float]]:
        """Size of the reconstructed volume in meters."""
        if self.bounds_min is None or self.bounds_max is None:
            return None
        return [
            self.bounds_max[0] - self.bounds_min[0],
            self.bounds_max[1] - self.bounds_min[1],
            self.bounds_max[2] - self.bounds_min[2],
        ]
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "frames_integrated": self.frames_integrated,
            "frames_skipped": self.frames_skipped,
            "frames_failed": self.frames_failed,
            "active_voxels": self.active_voxels,
            "active_blocks": self.active_blocks,
            "mesh_vertices": self.mesh_vertices,
            "mesh_triangles": self.mesh_triangles,
            "duration_seconds": self.duration_seconds,
            "avg_integration_time_ms": self.avg_integration_time_ms,
            "integration_fps": self.integration_fps,
            "bounds_min": self.bounds_min,
            "bounds_max": self.bounds_max,
            "volume_size": self.volume_size,
        }

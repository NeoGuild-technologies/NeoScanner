"""
Point cloud accumulation and management.

Handles accumulating point clouds from multiple keyframes,
filtering, downsampling, and merging.
"""

import logging
import threading
from typing import Optional, Tuple, List
from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

try:
    import open3d as o3d
    OPEN3D_AVAILABLE = True
except ImportError:
    OPEN3D_AVAILABLE = False

from core.tracking.types import KeyframeData, CameraPose

logger = logging.getLogger(__name__)


@dataclass
class PointCloudStats:
    """Statistics about the accumulated point cloud."""
    total_points: int = 0
    filtered_points: int = 0
    keyframes_integrated: int = 0
    bounds_min: Optional[NDArray[np.float32]] = None
    bounds_max: Optional[NDArray[np.float32]] = None
    
    @property
    def bounds_size(self) -> Optional[NDArray[np.float32]]:
        """Size of bounding box in each dimension."""
        if self.bounds_min is None or self.bounds_max is None:
            return None
        return self.bounds_max - self.bounds_min


class PointCloudAccumulator:
    """
    Accumulates and manages point clouds from scanning keyframes.
    
    Features:
    - Incremental point cloud accumulation
    - Voxel grid downsampling to manage memory
    - Statistical outlier removal
    - Bounding box tracking
    - Thread-safe operations
    
    Usage:
        accumulator = PointCloudAccumulator(voxel_size=0.005)
        
        # Add keyframes as they arrive
        accumulator.add_keyframe(keyframe_data)
        
        # Get current point cloud
        points, colors = accumulator.get_point_cloud()
        
        # Get Open3D point cloud for visualization/export
        pcd = accumulator.get_open3d_cloud()
    """
    
    def __init__(
        self,
        voxel_size: float = 0.005,
        max_points: int = 10_000_000,
        depth_min: float = 0.1,
        depth_max: float = 3.0,
        statistical_filter: bool = True,
        nb_neighbors: int = 20,
        std_ratio: float = 2.0,
    ):
        """
        Initialize point cloud accumulator.
        
        Args:
            voxel_size: Voxel size for downsampling (meters)
            max_points: Maximum points before forced downsampling
            depth_min: Minimum depth to include (meters)
            depth_max: Maximum depth to include (meters)
            statistical_filter: Apply statistical outlier removal
            nb_neighbors: Neighbors for statistical filter
            std_ratio: Std deviation ratio for statistical filter
        """
        if not OPEN3D_AVAILABLE:
            raise ImportError(
                "Open3D is required for point cloud accumulation. "
                "Install with: pip install open3d"
            )
        
        self._voxel_size = voxel_size
        self._max_points = max_points
        self._depth_min = depth_min
        self._depth_max = depth_max
        self._statistical_filter = statistical_filter
        self._nb_neighbors = nb_neighbors
        self._std_ratio = std_ratio
        
        # Accumulated point cloud
        self._cloud: o3d.geometry.PointCloud = o3d.geometry.PointCloud()
        self._lock = threading.Lock()
        
        # Statistics
        self._stats = PointCloudStats()
        self._keyframe_ids: set = set()
    
    def add_keyframe(self, keyframe: KeyframeData) -> bool:
        """
        Add a keyframe's point cloud to the accumulator.
        
        Args:
            keyframe: KeyframeData with point cloud in camera coordinates
            
        Returns:
            True if keyframe was added successfully
        """
        # Skip if already added
        if keyframe.id in self._keyframe_ids:
            return False
        
        # Get world-space point cloud
        world_points = keyframe.get_world_point_cloud()
        if world_points is None or len(world_points) == 0:
            logger.debug(f"Keyframe {keyframe.id} has no point cloud")
            return False
        
        # Create Open3D point cloud
        new_cloud = o3d.geometry.PointCloud()
        new_cloud.points = o3d.utility.Vector3dVector(world_points.astype(np.float64))
        
        # Add colors if available
        if keyframe.point_colors is not None:
            colors = keyframe.point_colors.astype(np.float64) / 255.0
            new_cloud.colors = o3d.utility.Vector3dVector(colors)
        
        # Filter by depth (distance from camera)
        if keyframe.frame.pose is not None:
            cam_pos = keyframe.frame.pose.position
            distances = np.linalg.norm(world_points - cam_pos, axis=1)
            mask = (distances >= self._depth_min) & (distances <= self._depth_max)
            new_cloud = new_cloud.select_by_index(np.where(mask)[0])
        
        # Apply statistical outlier removal
        if self._statistical_filter and len(new_cloud.points) > self._nb_neighbors:
            new_cloud, _ = new_cloud.remove_statistical_outlier(
                nb_neighbors=self._nb_neighbors,
                std_ratio=self._std_ratio
            )
        
        # Merge with existing cloud
        with self._lock:
            points_before = len(self._cloud.points)
            
            self._cloud += new_cloud
            self._keyframe_ids.add(keyframe.id)
            
            # Downsample if too many points
            if len(self._cloud.points) > self._max_points:
                self._cloud = self._cloud.voxel_down_sample(self._voxel_size)
                logger.info(
                    f"Downsampled from {len(self._cloud.points) + len(new_cloud.points)} "
                    f"to {len(self._cloud.points)} points"
                )
            
            # Update statistics
            self._stats.total_points += len(new_cloud.points)
            self._stats.filtered_points = len(self._cloud.points)
            self._stats.keyframes_integrated += 1
            self._update_bounds()
        
        logger.debug(
            f"Added keyframe {keyframe.id}: {len(new_cloud.points)} points, "
            f"total: {self._stats.filtered_points}"
        )
        return True
    
    def add_points(
        self,
        points: NDArray[np.float32],
        colors: Optional[NDArray[np.uint8]] = None,
        pose: Optional[CameraPose] = None,
    ) -> int:
        """
        Add raw points to the accumulator.
        
        Args:
            points: (N, 3) points in world or camera coordinates
            colors: Optional (N, 3) RGB colors (0-255)
            pose: If provided, transforms points from camera to world
            
        Returns:
            Number of points added after filtering
        """
        if len(points) == 0:
            return 0
        
        # Transform to world coordinates if pose provided
        if pose is not None:
            T = pose.to_matrix()
            points_h = np.hstack([points, np.ones((len(points), 1), dtype=np.float32)])
            points = (T @ points_h.T).T[:, :3].astype(np.float32)
        
        # Create Open3D cloud
        new_cloud = o3d.geometry.PointCloud()
        new_cloud.points = o3d.utility.Vector3dVector(points.astype(np.float64))
        
        if colors is not None:
            colors_float = colors.astype(np.float64) / 255.0
            new_cloud.colors = o3d.utility.Vector3dVector(colors_float)
        
        # Merge
        with self._lock:
            self._cloud += new_cloud
            
            # Downsample if needed
            if len(self._cloud.points) > self._max_points:
                self._cloud = self._cloud.voxel_down_sample(self._voxel_size)
            
            self._stats.total_points += len(points)
            self._stats.filtered_points = len(self._cloud.points)
            self._update_bounds()
        
        return len(new_cloud.points)
    
    def get_point_cloud(self) -> Tuple[NDArray[np.float32], Optional[NDArray[np.uint8]]]:
        """
        Get current accumulated point cloud as numpy arrays.
        
        Returns:
            Tuple of (points, colors) where:
            - points: (N, 3) float32 array of XYZ positions
            - colors: (N, 3) uint8 array of RGB colors, or None if no colors
        """
        with self._lock:
            points = np.asarray(self._cloud.points, dtype=np.float32)
            
            colors = None
            if self._cloud.has_colors():
                colors = (np.asarray(self._cloud.colors) * 255).astype(np.uint8)
            
            return points, colors
    
    def get_open3d_cloud(self) -> "o3d.geometry.PointCloud":
        """
        Get a copy of the current Open3D point cloud.
        
        Returns:
            Copy of accumulated point cloud
        """
        with self._lock:
            return o3d.geometry.PointCloud(self._cloud)
    
    def get_downsampled(self, voxel_size: Optional[float] = None) -> "o3d.geometry.PointCloud":
        """
        Get a downsampled copy of the point cloud.
        
        Args:
            voxel_size: Voxel size for downsampling (uses default if None)
            
        Returns:
            Downsampled point cloud copy
        """
        voxel = voxel_size or self._voxel_size
        with self._lock:
            return self._cloud.voxel_down_sample(voxel)
    
    def estimate_normals(
        self,
        search_radius: float = 0.02,
        max_nn: int = 30,
    ) -> "o3d.geometry.PointCloud":
        """
        Estimate normals for the point cloud.
        
        Args:
            search_radius: Radius for normal estimation
            max_nn: Maximum neighbors to consider
            
        Returns:
            Point cloud with normals (copy)
        """
        with self._lock:
            cloud = o3d.geometry.PointCloud(self._cloud)
        
        cloud.estimate_normals(
            search_param=o3d.geometry.KDTreeSearchParamHybrid(
                radius=search_radius,
                max_nn=max_nn
            )
        )
        
        # Orient normals consistently
        cloud.orient_normals_consistent_tangent_plane(k=15)
        
        return cloud
    
    @property
    def stats(self) -> PointCloudStats:
        """Get current statistics."""
        with self._lock:
            return PointCloudStats(
                total_points=self._stats.total_points,
                filtered_points=self._stats.filtered_points,
                keyframes_integrated=self._stats.keyframes_integrated,
                bounds_min=self._stats.bounds_min.copy() if self._stats.bounds_min is not None else None,
                bounds_max=self._stats.bounds_max.copy() if self._stats.bounds_max is not None else None,
            )
    
    @property
    def point_count(self) -> int:
        """Current number of points."""
        with self._lock:
            return len(self._cloud.points)
    
    @property
    def has_colors(self) -> bool:
        """Whether point cloud has color data."""
        with self._lock:
            return self._cloud.has_colors()
    
    def clear(self) -> None:
        """Clear all accumulated points."""
        with self._lock:
            self._cloud.clear()
            self._keyframe_ids.clear()
            self._stats = PointCloudStats()
    
    def save(self, path: str, write_ascii: bool = False) -> bool:
        """
        Save point cloud to file.
        
        Args:
            path: Output file path (.ply, .pcd, .xyz, etc.)
            write_ascii: Write ASCII format (larger but readable)
            
        Returns:
            True if saved successfully
        """
        try:
            with self._lock:
                cloud = o3d.geometry.PointCloud(self._cloud)
            
            o3d.io.write_point_cloud(path, cloud, write_ascii=write_ascii)
            logger.info(f"Saved point cloud to {path} ({len(cloud.points)} points)")
            return True
        except Exception as e:
            logger.error(f"Failed to save point cloud: {e}")
            return False
    
    def _update_bounds(self) -> None:
        """Update bounding box from current cloud (must hold lock)."""
        if len(self._cloud.points) == 0:
            self._stats.bounds_min = None
            self._stats.bounds_max = None
            return
        
        points = np.asarray(self._cloud.points)
        self._stats.bounds_min = points.min(axis=0).astype(np.float32)
        self._stats.bounds_max = points.max(axis=0).astype(np.float32)

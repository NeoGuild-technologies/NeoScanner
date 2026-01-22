"""
TSDF reconstruction engine using Open3D.

Provides real-time depth fusion using Open3D's ScalableTSDFVolume
for incremental 3D reconstruction from RGB-D frames.
"""

import logging
import time
import threading
from typing import Optional, Tuple, List, Callable
from pathlib import Path
from datetime import datetime

import numpy as np
from numpy.typing import NDArray
import open3d as o3d

from core.capture.base import CameraIntrinsics
from core.tracking.types import TrackedFrame, KeyframeData, CameraPose

from .types import TSDFConfig, TSDFStats, IntegrationResult

logger = logging.getLogger(__name__)


# Type aliases
MeshCallback = Callable[[o3d.geometry.TriangleMesh], None]
ProgressCallback = Callable[[int, int], None]  # (current, total)


class TSDFEngine:
    """
    TSDF (Truncated Signed Distance Function) reconstruction engine.
    
    Uses Open3D's ScalableTSDFVolume for memory-efficient, real-time
    depth fusion from RGB-D frames with known camera poses.
    
    Features:
    - Scalable volume that grows as needed (no pre-defined bounds)
    - Color integration from RGB images
    - Real-time mesh extraction via marching cubes
    - Thread-safe integration
    
    Usage:
        engine = TSDFEngine(config=TSDFConfig(voxel_size=0.005))
        
        # Integrate frames
        for frame in tracked_frames:
            result = engine.integrate_frame(frame)
            
        # Extract mesh
        mesh = engine.extract_mesh()
        
        # Save mesh
        engine.save_mesh("output.ply")
    """
    
    def __init__(self, config: Optional[TSDFConfig] = None):
        """
        Initialize TSDF engine.
        
        Args:
            config: TSDF configuration (uses defaults if None)
        """
        self._config = config or TSDFConfig()
        self._stats = TSDFStats()
        self._lock = threading.Lock()
        
        # Create TSDF volume
        self._volume: Optional[o3d.pipelines.integration.ScalableTSDFVolume] = None
        self._initialize_volume()
        
        # Cached intrinsics (converted to Open3D format)
        self._o3d_intrinsics: Optional[o3d.camera.PinholeCameraIntrinsic] = None
        self._last_intrinsics: Optional[CameraIntrinsics] = None
        
        # Current mesh (for incremental preview)
        self._current_mesh: Optional[o3d.geometry.TriangleMesh] = None
        
        # Frame tracking for periodic mesh extraction
        self._frames_since_mesh_extraction = 0
        
        # Callbacks
        self._mesh_callback: Optional[MeshCallback] = None
        
        logger.debug(f"TSDFEngine initialized: voxel={self._config.voxel_size}m")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @property
    def config(self) -> TSDFConfig:
        """Current configuration."""
        return self._config
    
    @property
    def stats(self) -> TSDFStats:
        """Current statistics."""
        with self._lock:
            return TSDFStats(
                start_time=self._stats.start_time,
                last_integration_time=self._stats.last_integration_time,
                frames_integrated=self._stats.frames_integrated,
                frames_skipped=self._stats.frames_skipped,
                frames_failed=self._stats.frames_failed,
                active_voxels=self._stats.active_voxels,
                active_blocks=self._stats.active_blocks,
                mesh_vertices=self._stats.mesh_vertices,
                mesh_triangles=self._stats.mesh_triangles,
                total_integration_time_ms=self._stats.total_integration_time_ms,
                last_mesh_extraction_time_ms=self._stats.last_mesh_extraction_time_ms,
                bounds_min=self._stats.bounds_min,
                bounds_max=self._stats.bounds_max,
            )
    
    @property
    def has_data(self) -> bool:
        """Whether any frames have been integrated."""
        return self._stats.frames_integrated > 0
    
    @property
    def current_mesh(self) -> Optional[o3d.geometry.TriangleMesh]:
        """Most recently extracted mesh."""
        return self._current_mesh
    
    # -------------------------------------------------------------------------
    # Callback setters
    # -------------------------------------------------------------------------
    
    def set_mesh_callback(self, callback: Optional[MeshCallback]) -> None:
        """Set callback for mesh extraction events."""
        self._mesh_callback = callback
    
    # -------------------------------------------------------------------------
    # Volume management
    # -------------------------------------------------------------------------
    
    def _initialize_volume(self) -> None:
        """Initialize or reset the TSDF volume."""
        cfg = self._config
        
        self._volume = o3d.pipelines.integration.ScalableTSDFVolume(
            voxel_length=cfg.voxel_size,
            sdf_trunc=cfg.sdf_trunc,
            color_type=o3d.pipelines.integration.TSDFVolumeColorType.RGB8,
        )
        
        logger.debug("TSDF volume initialized")
    
    def reset(self) -> None:
        """Reset the TSDF volume and statistics."""
        with self._lock:
            self._initialize_volume()
            self._stats = TSDFStats()
            self._current_mesh = None
            self._frames_since_mesh_extraction = 0
            self._o3d_intrinsics = None
            self._last_intrinsics = None
        
        logger.info("TSDFEngine reset")
    
    # -------------------------------------------------------------------------
    # Integration methods
    # -------------------------------------------------------------------------
    
    def integrate_frame(
        self,
        frame: TrackedFrame,
        intrinsics: Optional[CameraIntrinsics] = None,
    ) -> IntegrationResult:
        """
        Integrate a single RGB-D frame into the TSDF volume.
        
        Args:
            frame: Tracked frame with RGB, depth, and pose
            intrinsics: Camera intrinsics (uses frame.intrinsics if None)
            
        Returns:
            IntegrationResult with success status and metrics
        """
        start_time = time.perf_counter()
        
        # Validate frame
        if not frame.has_depth:
            return IntegrationResult(
                success=False,
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                error_message="Frame has no depth data",
            )
        
        if not frame.has_pose:
            with self._lock:
                self._stats.frames_skipped += 1
            return IntegrationResult(
                success=False,
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                error_message="Frame has no valid pose",
            )
        
        # Get intrinsics
        intr = intrinsics or frame.intrinsics
        if intr is None:
            return IntegrationResult(
                success=False,
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                error_message="No camera intrinsics available",
            )
        
        try:
            # Convert to Open3D format
            o3d_intrinsics = self._get_o3d_intrinsics(intr, frame.width, frame.height)
            
            # Create Open3D RGBD image
            rgbd = self._create_rgbd_image(frame.rgb, frame.depth)
            
            # Get camera-to-world transform (Open3D expects world-to-camera)
            extrinsic = frame.pose.to_inverse_matrix()
            
            # Integrate into volume
            with self._lock:
                # Initialize start time if first frame
                if self._stats.start_time is None:
                    self._stats.start_time = datetime.now()
                
                self._volume.integrate(rgbd, o3d_intrinsics, extrinsic)
                
                # Update stats
                self._stats.frames_integrated += 1
                self._stats.last_integration_time = datetime.now()
                self._frames_since_mesh_extraction += 1
            
            # Calculate integration time
            integration_time_ms = (time.perf_counter() - start_time) * 1000
            
            with self._lock:
                self._stats.total_integration_time_ms += integration_time_ms
            
            # Periodic mesh extraction
            if (
                self._config.extract_mesh_every_n_frames > 0
                and self._frames_since_mesh_extraction >= self._config.extract_mesh_every_n_frames
            ):
                self._extract_mesh_internal()
            
            return IntegrationResult(
                success=True,
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                integration_time_ms=integration_time_ms,
                pose_matrix=frame.pose.to_matrix(),
            )
            
        except Exception as e:
            logger.error(f"Frame integration failed: {e}", exc_info=True)
            with self._lock:
                self._stats.frames_failed += 1
            return IntegrationResult(
                success=False,
                frame_index=frame.frame_index,
                timestamp=frame.timestamp,
                error_message=str(e),
            )
    
    def integrate_keyframe(
        self,
        keyframe: KeyframeData,
        intrinsics: Optional[CameraIntrinsics] = None,
    ) -> IntegrationResult:
        """
        Integrate a keyframe into the TSDF volume.
        
        Args:
            keyframe: Keyframe with tracked frame data
            intrinsics: Camera intrinsics (uses keyframe.frame.intrinsics if None)
            
        Returns:
            IntegrationResult with success status
        """
        return self.integrate_frame(keyframe.frame, intrinsics)
    
    def integrate_batch(
        self,
        frames: List[TrackedFrame],
        intrinsics: Optional[CameraIntrinsics] = None,
        progress_callback: Optional[ProgressCallback] = None,
    ) -> List[IntegrationResult]:
        """
        Integrate a batch of frames.
        
        Args:
            frames: List of tracked frames
            intrinsics: Shared camera intrinsics
            progress_callback: Optional callback for progress updates
            
        Returns:
            List of IntegrationResults
        """
        results = []
        total = len(frames)
        
        for i, frame in enumerate(frames):
            result = self.integrate_frame(frame, intrinsics)
            results.append(result)
            
            if progress_callback:
                progress_callback(i + 1, total)
        
        return results
    
    # -------------------------------------------------------------------------
    # Mesh extraction
    # -------------------------------------------------------------------------
    
    def extract_mesh(
        self,
        remove_small_components: Optional[bool] = None,
    ) -> Optional[o3d.geometry.TriangleMesh]:
        """
        Extract triangle mesh from TSDF volume using marching cubes.
        
        Args:
            remove_small_components: Whether to filter small disconnected parts
                                    (uses config default if None)
        
        Returns:
            Open3D TriangleMesh, or None if extraction fails
        """
        return self._extract_mesh_internal(remove_small_components)
    
    def _extract_mesh_internal(
        self,
        remove_small_components: Optional[bool] = None,
    ) -> Optional[o3d.geometry.TriangleMesh]:
        """Internal mesh extraction with locking."""
        if not self.has_data:
            logger.warning("Cannot extract mesh: no frames integrated")
            return None
        
        start_time = time.perf_counter()
        
        try:
            with self._lock:
                # Extract mesh from TSDF volume
                mesh = self._volume.extract_triangle_mesh()
            
            if mesh is None or len(mesh.vertices) == 0:
                logger.warning("Mesh extraction produced empty mesh")
                return None
            
            # Compute normals
            mesh.compute_vertex_normals()
            
            # Remove small components if requested
            should_remove = (
                remove_small_components 
                if remove_small_components is not None 
                else self._config.remove_small_components
            )
            
            if should_remove and self._config.min_component_size > 0:
                mesh = self._remove_small_components(mesh)
            
            # Update stats
            extraction_time_ms = (time.perf_counter() - start_time) * 1000
            
            with self._lock:
                self._stats.mesh_vertices = len(mesh.vertices)
                self._stats.mesh_triangles = len(mesh.triangles)
                self._stats.last_mesh_extraction_time_ms = extraction_time_ms
                self._frames_since_mesh_extraction = 0
                
                # Update bounds
                if len(mesh.vertices) > 0:
                    vertices = np.asarray(mesh.vertices)
                    self._stats.bounds_min = vertices.min(axis=0).tolist()
                    self._stats.bounds_max = vertices.max(axis=0).tolist()
            
            self._current_mesh = mesh
            
            logger.debug(
                f"Mesh extracted: {len(mesh.vertices)} vertices, "
                f"{len(mesh.triangles)} triangles in {extraction_time_ms:.1f}ms"
            )
            
            # Fire callback
            if self._mesh_callback:
                try:
                    self._mesh_callback(mesh)
                except Exception as e:
                    logger.warning(f"Mesh callback error: {e}")
            
            return mesh
            
        except Exception as e:
            logger.error(f"Mesh extraction failed: {e}", exc_info=True)
            return None
    
    def _remove_small_components(
        self,
        mesh: o3d.geometry.TriangleMesh,
    ) -> o3d.geometry.TriangleMesh:
        """Remove small disconnected components from mesh."""
        try:
            # Get connected components
            triangle_clusters, cluster_n_triangles, _ = (
                mesh.cluster_connected_triangles()
            )
            triangle_clusters = np.asarray(triangle_clusters)
            cluster_n_triangles = np.asarray(cluster_n_triangles)
            
            # Keep only components with enough triangles
            # Convert from triangle count to approximate vertex count (roughly 2x)
            min_triangles = self._config.min_component_size // 2
            
            triangles_to_remove = cluster_n_triangles[triangle_clusters] < min_triangles
            mesh.remove_triangles_by_mask(triangles_to_remove)
            mesh.remove_unreferenced_vertices()
            
            removed_count = np.sum(triangles_to_remove)
            if removed_count > 0:
                logger.debug(f"Removed {removed_count} triangles from small components")
            
            return mesh
            
        except Exception as e:
            logger.warning(f"Failed to remove small components: {e}")
            return mesh
    
    def extract_point_cloud(self) -> Optional[o3d.geometry.PointCloud]:
        """
        Extract point cloud from TSDF volume.
        
        Returns:
            Open3D PointCloud, or None if extraction fails
        """
        if not self.has_data:
            return None
        
        try:
            with self._lock:
                pcd = self._volume.extract_point_cloud()
            
            if pcd is None or len(pcd.points) == 0:
                return None
            
            return pcd
            
        except Exception as e:
            logger.error(f"Point cloud extraction failed: {e}")
            return None
    
    # -------------------------------------------------------------------------
    # Export methods
    # -------------------------------------------------------------------------
    
    def save_mesh(
        self,
        path: str,
        mesh: Optional[o3d.geometry.TriangleMesh] = None,
    ) -> bool:
        """
        Save mesh to file.
        
        Args:
            path: Output file path (.ply, .obj, .stl, .glb)
            mesh: Mesh to save (extracts new mesh if None)
            
        Returns:
            True if saved successfully
        """
        if mesh is None:
            mesh = self.extract_mesh()
        
        if mesh is None:
            logger.error("No mesh to save")
            return False
        
        try:
            path_obj = Path(path)
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            
            o3d.io.write_triangle_mesh(str(path), mesh)
            logger.info(f"Saved mesh to {path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save mesh: {e}")
            return False
    
    def save_point_cloud(
        self,
        path: str,
        pcd: Optional[o3d.geometry.PointCloud] = None,
    ) -> bool:
        """
        Save point cloud to file.
        
        Args:
            path: Output file path (.ply, .pcd, .xyz)
            pcd: Point cloud to save (extracts new if None)
            
        Returns:
            True if saved successfully
        """
        if pcd is None:
            pcd = self.extract_point_cloud()
        
        if pcd is None:
            logger.error("No point cloud to save")
            return False
        
        try:
            path_obj = Path(path)
            path_obj.parent.mkdir(parents=True, exist_ok=True)
            
            o3d.io.write_point_cloud(str(path), pcd)
            logger.info(f"Saved point cloud to {path}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to save point cloud: {e}")
            return False
    
    # -------------------------------------------------------------------------
    # Utility methods
    # -------------------------------------------------------------------------
    
    def _get_o3d_intrinsics(
        self,
        intrinsics: CameraIntrinsics,
        width: int,
        height: int,
    ) -> o3d.camera.PinholeCameraIntrinsic:
        """Convert to Open3D camera intrinsics."""
        # Cache intrinsics to avoid recreation
        if (
            self._o3d_intrinsics is not None
            and self._last_intrinsics is not None
            and self._last_intrinsics.fx == intrinsics.fx
            and self._last_intrinsics.fy == intrinsics.fy
            and self._last_intrinsics.cx == intrinsics.cx
            and self._last_intrinsics.cy == intrinsics.cy
        ):
            return self._o3d_intrinsics
        
        self._o3d_intrinsics = o3d.camera.PinholeCameraIntrinsic(
            width=width,
            height=height,
            fx=intrinsics.fx,
            fy=intrinsics.fy,
            cx=intrinsics.cx,
            cy=intrinsics.cy,
        )
        self._last_intrinsics = intrinsics
        
        return self._o3d_intrinsics
    
    def _create_rgbd_image(
        self,
        rgb: NDArray[np.uint8],
        depth: NDArray,
    ) -> o3d.geometry.RGBDImage:
        """Create Open3D RGBD image from numpy arrays."""
        # Ensure RGB is in correct format
        if rgb.dtype != np.uint8:
            rgb = rgb.astype(np.uint8)
        
        # Ensure depth is float32 in meters
        if depth.dtype != np.float32:
            depth = depth.astype(np.float32)
        
        # Apply depth scale if needed
        if self._config.depth_scale != 1.0:
            depth = depth / self._config.depth_scale
        
        # Create Open3D images
        color_o3d = o3d.geometry.Image(rgb)
        depth_o3d = o3d.geometry.Image(depth)
        
        # Create RGBD with depth filtering
        rgbd = o3d.geometry.RGBDImage.create_from_color_and_depth(
            color_o3d,
            depth_o3d,
            depth_scale=1.0,  # Already in meters
            depth_trunc=self._config.depth_max,
            convert_rgb_to_intensity=False,
        )
        
        return rgbd
    
    def get_mesh_numpy(
        self,
        mesh: Optional[o3d.geometry.TriangleMesh] = None,
    ) -> Optional[Tuple[NDArray[np.float32], NDArray[np.int32], Optional[NDArray[np.uint8]]]]:
        """
        Get mesh data as numpy arrays.
        
        Args:
            mesh: Mesh to convert (uses current mesh if None)
            
        Returns:
            Tuple of (vertices, triangles, colors) or None
        """
        if mesh is None:
            mesh = self._current_mesh
        
        if mesh is None:
            return None
        
        vertices = np.asarray(mesh.vertices, dtype=np.float32)
        triangles = np.asarray(mesh.triangles, dtype=np.int32)
        
        colors = None
        if mesh.has_vertex_colors():
            colors = (np.asarray(mesh.vertex_colors) * 255).astype(np.uint8)
        
        return vertices, triangles, colors

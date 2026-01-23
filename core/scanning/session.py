"""
Scan session orchestration.

High-level class that coordinates tracking, capture, point cloud
accumulation, and TSDF mesh reconstruction for a complete 3D scanning session.
"""

import logging
import threading
import json
from typing import Optional, Callable, List, Dict, Any
from pathlib import Path
from datetime import datetime
from uuid import UUID, uuid4

import numpy as np
import open3d as o3d

from core.tracking.base import TrackingProvider
from core.tracking.types import (
    CameraPose,
    TrackedFrame,
    KeyframeData,
    TrackingStatus,
)
from core.tracking.spectacular import SPECTACULAR_AVAILABLE
from core.reconstruction.tsdf import TSDFEngine, TSDFConfig

from .types import ScanState, ScanConfig, ScanStats
from .point_cloud import PointCloudAccumulator

logger = logging.getLogger(__name__)


# Callback types
StateCallback = Callable[[ScanState], None]
FrameCallback = Callable[[TrackedFrame], None]
KeyframeCallback = Callable[[KeyframeData], None]
StatsCallback = Callable[[ScanStats], None]
MeshCallback = Callable[[o3d.geometry.TriangleMesh], None]


class ScanSession:
    """
    Orchestrates a complete 3D scanning session.
    
    Manages the tracking provider, accumulates point clouds from keyframes,
    and provides callbacks for UI updates.
    
    Lifecycle:
        1. Create session with config
        2. start() - Initialize tracking and begin capture
        3. Callbacks fire as frames/keyframes arrive
        4. pause()/resume() - Temporarily stop/continue
        5. stop() - End scan and finalize data
        6. export() - Save results
    
    Usage:
        session = ScanSession(
            session_id=uuid4(),
            config=ScanConfig(voxel_size=0.005),
        )
        
        session.on_state_change = lambda s: print(f"State: {s}")
        session.on_frame = lambda f: update_preview(f.rgb)
        session.on_keyframe = lambda kf: print(f"Keyframe {kf.id}")
        
        session.start()
        # ... scanning happens via callbacks ...
        session.stop()
        
        # Get results
        points, colors = session.get_point_cloud()
        session.save_point_cloud("scan.ply")
    """
    
    def __init__(
        self,
        session_id: Optional[UUID] = None,
        config: Optional[ScanConfig] = None,
        tracking_provider: Optional[TrackingProvider] = None,
    ):
        """
        Initialize scan session.
        
        Args:
            session_id: Unique session identifier (auto-generated if None)
            config: Scan configuration (uses defaults if None)
            tracking_provider: Custom tracking provider (creates SpectacularPipeline if None)
        """
        self._id = session_id or uuid4()
        self._config = config or ScanConfig()
        
        # Create tracking provider if not provided
        if tracking_provider is None:
            if not SPECTACULAR_AVAILABLE:
                raise ImportError(
                    "Spectacular AI SDK required for scanning. "
                    "Install with: pip install spectacularAI[full]"
                )
            from core.tracking.spectacular import SpectacularPipeline
            tracking_provider = SpectacularPipeline(
                use_slam=self._config.use_slam,
                use_depth=self._config.capture_depth,
                keyframe_every_nth_frame=self._config.keyframe_every_nth_frame,
            )
        
        self._tracking = tracking_provider
        
        # Point cloud accumulator
        self._accumulator = PointCloudAccumulator(
            voxel_size=self._config.voxel_size,
            max_points=self._config.max_points,
            depth_min=self._config.depth_min,
            depth_max=self._config.depth_max,
        )
        
        # TSDF reconstruction engine
        self._tsdf_engine: Optional[TSDFEngine] = None
        if self._config.enable_tsdf:
            tsdf_config = TSDFConfig(
                voxel_size=self._config.tsdf_voxel_size,
                sdf_trunc=self._config.tsdf_sdf_trunc,
                depth_min=self._config.depth_min,
                depth_max=self._config.depth_max,
            )
            self._tsdf_engine = TSDFEngine(config=tsdf_config)
        
        # Frame counter for TSDF integration throttling
        self._tsdf_frame_counter = 0
        
        # State
        self._state = ScanState.IDLE
        self._stats = ScanStats()
        self._lock = threading.Lock()
        
        # Keyframe management
        self._keyframes: Dict[int, KeyframeData] = {}
        self._last_keyframe_pose: Optional[CameraPose] = None
        
        # Callbacks
        self._state_callback: Optional[StateCallback] = None
        self._frame_callback: Optional[FrameCallback] = None
        self._keyframe_callback: Optional[KeyframeCallback] = None
        self._stats_callback: Optional[StatsCallback] = None
        self._mesh_callback: Optional[MeshCallback] = None
        
        # Current frame for preview
        self._current_frame: Optional[TrackedFrame] = None
        
        # Cached mesh (extracted on demand or periodically)
        self._current_mesh: Optional[o3d.geometry.TriangleMesh] = None
        
        # Output directory
        self._output_dir: Optional[Path] = None
        if self._config.output_dir:
            self._output_dir = Path(self._config.output_dir)
            self._output_dir.mkdir(parents=True, exist_ok=True)
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @property
    def id(self) -> UUID:
        """Session unique identifier."""
        return self._id
    
    @property
    def state(self) -> ScanState:
        """Current scan state."""
        return self._state
    
    @property
    def config(self) -> ScanConfig:
        """Session configuration."""
        return self._config
    
    @property
    def stats(self) -> ScanStats:
        """Current scan statistics."""
        with self._lock:
            # Get TSDF stats if available
            mesh_vertices = 0
            mesh_triangles = 0
            tsdf_frames_integrated = 0
            tsdf_bounds_min = None
            tsdf_bounds_max = None
            
            if self._tsdf_engine is not None:
                tsdf_stats = self._tsdf_engine.stats
                mesh_vertices = tsdf_stats.mesh_vertices
                mesh_triangles = tsdf_stats.mesh_triangles
                tsdf_frames_integrated = tsdf_stats.frames_integrated
                tsdf_bounds_min = tsdf_stats.bounds_min
                tsdf_bounds_max = tsdf_stats.bounds_max
            
            # Use TSDF bounds if available, otherwise use accumulator bounds
            bounds_min = tsdf_bounds_min
            bounds_max = tsdf_bounds_max
            if bounds_min is None:
                bounds_min = list(self._accumulator.stats.bounds_min) if self._accumulator.stats.bounds_min is not None else None
            if bounds_max is None:
                bounds_max = list(self._accumulator.stats.bounds_max) if self._accumulator.stats.bounds_max is not None else None
            
            return ScanStats(
                start_time=self._stats.start_time,
                end_time=self._stats.end_time,
                total_frames=self._stats.total_frames,
                tracked_frames=self._stats.tracked_frames,
                keyframes=self._stats.keyframes,
                dropped_frames=self._stats.dropped_frames,
                total_points=self._accumulator.stats.total_points,
                points_after_filter=self._accumulator.stats.filtered_points,
                mesh_vertices=mesh_vertices,
                mesh_triangles=mesh_triangles,
                tsdf_frames_integrated=tsdf_frames_integrated,
                tracking_lost_count=self._stats.tracking_lost_count,
                avg_tracking_confidence=self._stats.avg_tracking_confidence,
                bounds_min=bounds_min,
                bounds_max=bounds_max,
            )
    
    @property
    def is_scanning(self) -> bool:
        """Whether actively scanning."""
        return self._state == ScanState.SCANNING
    
    @property
    def is_paused(self) -> bool:
        """Whether scan is paused."""
        return self._state == ScanState.PAUSED
    
    @property
    def current_frame(self) -> Optional[TrackedFrame]:
        """Most recent tracked frame."""
        return self._current_frame
    
    @property
    def keyframe_count(self) -> int:
        """Number of keyframes captured."""
        return len(self._keyframes)
    
    @property
    def point_count(self) -> int:
        """Current number of accumulated points."""
        return self._accumulator.point_count
    
    @property
    def mesh_vertex_count(self) -> int:
        """Number of vertices in current mesh."""
        if self._tsdf_engine:
            return self._tsdf_engine.stats.mesh_vertices
        return 0
    
    @property
    def mesh_triangle_count(self) -> int:
        """Number of triangles in current mesh."""
        if self._tsdf_engine:
            return self._tsdf_engine.stats.mesh_triangles
        return 0
    
    @property
    def tsdf_enabled(self) -> bool:
        """Whether TSDF reconstruction is enabled."""
        return self._tsdf_engine is not None
    
    @property
    def current_mesh(self) -> Optional[o3d.geometry.TriangleMesh]:
        """Get current mesh (may be None if not yet extracted)."""
        return self._current_mesh
    
    # -------------------------------------------------------------------------
    # Callback setters
    # -------------------------------------------------------------------------
    
    @property
    def on_state_change(self) -> Optional[StateCallback]:
        """Callback when state changes."""
        return self._state_callback
    
    @on_state_change.setter
    def on_state_change(self, callback: Optional[StateCallback]) -> None:
        self._state_callback = callback
    
    @property
    def on_frame(self) -> Optional[FrameCallback]:
        """Callback for each tracked frame."""
        return self._frame_callback
    
    @on_frame.setter
    def on_frame(self, callback: Optional[FrameCallback]) -> None:
        self._frame_callback = callback
    
    @property
    def on_keyframe(self) -> Optional[KeyframeCallback]:
        """Callback for new keyframes."""
        return self._keyframe_callback
    
    @on_keyframe.setter
    def on_keyframe(self, callback: Optional[KeyframeCallback]) -> None:
        self._keyframe_callback = callback
    
    @property
    def on_stats_update(self) -> Optional[StatsCallback]:
        """Callback for stats updates."""
        return self._stats_callback
    
    @on_stats_update.setter
    def on_stats_update(self, callback: Optional[StatsCallback]) -> None:
        self._stats_callback = callback
    
    @property
    def on_mesh_update(self) -> Optional[MeshCallback]:
        """Callback for mesh extraction events."""
        return self._mesh_callback
    
    @on_mesh_update.setter
    def on_mesh_update(self, callback: Optional[MeshCallback]) -> None:
        self._mesh_callback = callback
        # Also set callback on TSDF engine
        if self._tsdf_engine:
            self._tsdf_engine.set_mesh_callback(callback)
    
    # -------------------------------------------------------------------------
    # Lifecycle methods
    # -------------------------------------------------------------------------
    
    def start(self, device_id: Optional[str] = None) -> bool:
        """
        Start scanning session.
        
        Args:
            device_id: Optional camera device ID
            
        Returns:
            True if started successfully
        """
        if self._state not in (ScanState.IDLE, ScanState.COMPLETED, ScanState.FAILED):
            logger.warning(f"Cannot start from state {self._state}")
            return False
        
        self._set_state(ScanState.INITIALIZING)
        
        # Reset stats
        with self._lock:
            self._stats = ScanStats(start_time=datetime.now())
            self._keyframes.clear()
            self._last_keyframe_pose = None
            self._tsdf_frame_counter = 0
        
        self._accumulator.clear()
        
        # Reset TSDF engine
        if self._tsdf_engine:
            self._tsdf_engine.reset()
            self._current_mesh = None
        
        # Set up tracking callbacks
        self._tracking.set_frame_callback(self._on_tracking_frame)
        self._tracking.set_keyframe_callback(self._on_tracking_keyframe)
        self._tracking.set_pose_callback(self._on_tracking_pose)
        
        # Start tracking
        logger.info(f"Starting scan session {self._id}")
        if not self._tracking.start(device_id):
            logger.error("Failed to start tracking")
            self._set_state(ScanState.FAILED)
            return False
        
        self._set_state(ScanState.SCANNING)
        logger.info("Scan session started successfully")
        return True
    
    def stop(self) -> bool:
        """
        Stop scanning and finalize data.
        
        Returns:
            True if stopped successfully
        """
        if self._state not in (ScanState.SCANNING, ScanState.PAUSED):
            logger.warning(f"Cannot stop from state {self._state}")
            return False
        
        self._set_state(ScanState.FINALIZING)
        
        # Stop tracking
        self._tracking.stop()
        
        # Update stats
        with self._lock:
            self._stats.end_time = datetime.now()
        
        # Extract final mesh from TSDF
        if self._tsdf_engine and self._tsdf_engine.has_data:
            logger.info("Extracting final mesh from TSDF volume...")
            self._current_mesh = self._tsdf_engine.extract_mesh()
            if self._current_mesh:
                logger.info(
                    f"Final mesh: {len(self._current_mesh.vertices)} vertices, "
                    f"{len(self._current_mesh.triangles)} triangles"
                )
        
        # Save data if configured
        if self._output_dir:
            if self._config.save_point_clouds:
                self.save_point_cloud(str(self._output_dir / "scan.ply"))
            
            if self._config.save_mesh and self._current_mesh:
                self.save_mesh(str(self._output_dir / "scan_mesh.ply"))
            
            self.save_metadata(str(self._output_dir / "scan_metadata.json"))
        
        self._set_state(ScanState.COMPLETED)
        logger.info(f"Scan session completed: {self.stats.to_dict()}")
        return True
    
    def pause(self) -> bool:
        """
        Pause scanning temporarily.
        
        Returns:
            True if paused successfully
        """
        if self._state != ScanState.SCANNING:
            return False
        
        self._set_state(ScanState.PAUSED)
        logger.info("Scan session paused")
        return True
    
    def resume(self) -> bool:
        """
        Resume paused scanning.
        
        Returns:
            True if resumed successfully
        """
        if self._state != ScanState.PAUSED:
            return False
        
        self._set_state(ScanState.SCANNING)
        logger.info("Scan session resumed")
        return True
    
    def cancel(self) -> None:
        """Cancel scanning and discard data."""
        if self._tracking.is_running:
            self._tracking.stop()
        
        self._accumulator.clear()
        self._keyframes.clear()
        
        # Reset TSDF
        if self._tsdf_engine:
            self._tsdf_engine.reset()
            self._current_mesh = None
        
        self._set_state(ScanState.IDLE)
        logger.info("Scan session cancelled")
    
    # -------------------------------------------------------------------------
    # Data access
    # -------------------------------------------------------------------------
    
    def get_point_cloud(self):
        """
        Get accumulated point cloud.
        
        Returns:
            Tuple of (points, colors) numpy arrays
        """
        return self._accumulator.get_point_cloud()
    
    def get_open3d_cloud(self):
        """Get Open3D point cloud object."""
        return self._accumulator.get_open3d_cloud()
    
    def get_keyframes(self) -> List[KeyframeData]:
        """Get list of all keyframes."""
        return list(self._keyframes.values())
    
    def get_keyframe(self, keyframe_id: int) -> Optional[KeyframeData]:
        """Get keyframe by ID."""
        return self._keyframes.get(keyframe_id)
    
    def get_mesh(self, extract_new: bool = False) -> Optional[o3d.geometry.TriangleMesh]:
        """
        Get the reconstructed mesh.
        
        Args:
            extract_new: If True, extract fresh mesh from TSDF volume.
                        If False, return cached mesh.
        
        Returns:
            Open3D TriangleMesh, or None if not available
        """
        if not self._tsdf_engine:
            return None
        
        if extract_new or self._current_mesh is None:
            self._current_mesh = self._tsdf_engine.extract_mesh()
            
            # Fire callback if mesh was extracted
            if self._current_mesh and self._mesh_callback:
                try:
                    self._mesh_callback(self._current_mesh)
                except Exception as e:
                    logger.warning(f"Mesh callback error: {e}")
        
        return self._current_mesh
    
    def extract_mesh(self) -> Optional[o3d.geometry.TriangleMesh]:
        """
        Extract a fresh mesh from the TSDF volume.
        
        Returns:
            Open3D TriangleMesh, or None if not available
        """
        return self.get_mesh(extract_new=True)
    
    # -------------------------------------------------------------------------
    # Export methods
    # -------------------------------------------------------------------------
    
    def save_point_cloud(self, path: str) -> bool:
        """
        Save point cloud to file.
        
        Args:
            path: Output file path (.ply, .pcd, etc.)
            
        Returns:
            True if saved successfully
        """
        return self._accumulator.save(path)
    
    def save_mesh(self, path: str, extract_new: bool = False) -> bool:
        """
        Save mesh to file.
        
        Args:
            path: Output file path (.ply, .obj, .stl, .glb)
            extract_new: If True, extract fresh mesh before saving
            
        Returns:
            True if saved successfully
        """
        if not self._tsdf_engine:
            logger.error("TSDF not enabled, cannot save mesh")
            return False
        
        mesh = self.get_mesh(extract_new=extract_new)
        if mesh is None:
            logger.error("No mesh to save")
            return False
        
        return self._tsdf_engine.save_mesh(path, mesh)
    
    def save_metadata(self, path: str) -> bool:
        """
        Save scan metadata to JSON file.
        
        Args:
            path: Output file path
            
        Returns:
            True if saved successfully
        """
        try:
            metadata = {
                "session_id": str(self._id),
                "config": {
                    "use_slam": self._config.use_slam,
                    "voxel_size": self._config.voxel_size,
                    "depth_min": self._config.depth_min,
                    "depth_max": self._config.depth_max,
                    "enable_tsdf": self._config.enable_tsdf,
                    "tsdf_voxel_size": self._config.tsdf_voxel_size,
                    "tsdf_sdf_trunc": self._config.tsdf_sdf_trunc,
                },
                "stats": self.stats.to_dict(),
                "keyframe_count": len(self._keyframes),
            }
            
            with open(path, 'w') as f:
                json.dump(metadata, f, indent=2)
            
            logger.info(f"Saved metadata to {path}")
            return True
        except Exception as e:
            logger.error(f"Failed to save metadata: {e}")
            return False
    
    # -------------------------------------------------------------------------
    # Internal tracking callbacks
    # -------------------------------------------------------------------------
    
    def _on_tracking_frame(self, frame: TrackedFrame) -> None:
        """Handle tracked frame from provider."""
        if self._state != ScanState.SCANNING:
            return
        
        # Update current frame
        self._current_frame = frame
        
        # Update stats
        with self._lock:
            self._stats.total_frames += 1
            if frame.has_pose:
                self._stats.tracked_frames += 1
            else:
                self._stats.dropped_frames += 1
            self._tsdf_frame_counter += 1
        
        # Integrate into TSDF volume - integrate EVERY frame that has depth+pose
        # (ignore tsdf_integrate_every_n_frames for now to ensure we get data)
        if self._tsdf_engine:
            if not frame.has_pose:
                pass  # Silently skip - most frames without pose is normal
            elif not frame.has_depth:
                pass  # Silently skip - VIO frames don't have depth, only keyframes do
            else:
                # Frame has both pose and depth - integrate it!
                logger.debug(f"TSDF integrating frame {frame.frame_index} with depth shape {frame.depth.shape}")
                result = self._tsdf_engine.integrate_frame(frame)
                if not result.success and result.error_message:
                    logger.debug(f"TSDF integration failed: {result.error_message}")
                else:
                    logger.debug(f"TSDF integration success: {result.points_integrated} points")
        
        # Fire callback
        if self._frame_callback:
            try:
                self._frame_callback(frame)
            except Exception as e:
                logger.warning(f"Frame callback error: {e}")
    
    def _on_tracking_keyframe(self, keyframe: KeyframeData) -> None:
        """Handle new keyframe from SLAM."""
        if self._state != ScanState.SCANNING:
            return
        
        # Check if we should accept this keyframe
        if not self._should_accept_keyframe(keyframe):
            return
        
        # Add to accumulator
        if keyframe.has_point_cloud:
            self._accumulator.add_keyframe(keyframe)
        
        # Store keyframe
        with self._lock:
            self._keyframes[keyframe.id] = keyframe
            self._stats.keyframes += 1
            if keyframe.frame.pose:
                self._last_keyframe_pose = keyframe.frame.pose
        
        logger.debug(
            f"Keyframe {keyframe.id}: {keyframe.point_count} points, "
            f"total: {self._accumulator.point_count}"
        )
        
        # Fire callback
        if self._keyframe_callback:
            try:
                self._keyframe_callback(keyframe)
            except Exception as e:
                logger.warning(f"Keyframe callback error: {e}")
        
        # Periodic stats update
        if len(self._keyframes) % 5 == 0 and self._stats_callback:
            try:
                self._stats_callback(self.stats)
            except Exception as e:
                logger.warning(f"Stats callback error: {e}")
    
    def _on_tracking_pose(self, pose: CameraPose) -> None:
        """Handle pose update from tracking."""
        if self._state != ScanState.SCANNING:
            return
        
        # Check for tracking lost
        if pose.tracking_status == TrackingStatus.LOST:
            with self._lock:
                self._stats.tracking_lost_count += 1
    
    def _should_accept_keyframe(self, keyframe: KeyframeData) -> bool:
        """Check if keyframe meets acceptance criteria."""
        # Always accept if no previous keyframe
        if self._last_keyframe_pose is None:
            return True
        
        # Check minimum distance
        if keyframe.frame.pose is None:
            return False
        
        distance = keyframe.frame.pose.distance_to(self._last_keyframe_pose)
        if distance < self._config.min_keyframe_distance:
            return False
        
        # Could also check rotation, but distance is usually sufficient
        return True
    
    def _set_state(self, state: ScanState) -> None:
        """Update state and fire callback."""
        old_state = self._state
        self._state = state
        
        if old_state != state:
            logger.debug(f"State: {old_state.value} -> {state.value}")
            if self._state_callback:
                try:
                    self._state_callback(state)
                except Exception as e:
                    logger.warning(f"State callback error: {e}")

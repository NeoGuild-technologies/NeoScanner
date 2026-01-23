"""
Scanning controller for 3D scanning workflow.

Provides QML interface to the ScanSession and SpectacularPipeline.
"""

from typing import Optional
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QTimer
from PySide6.QtGui import QImage
from loguru import logger
import numpy as np

from core.scanning import ScanSession, ScanConfig, ScanState, ScanStats
from core.tracking.types import TrackedFrame, KeyframeData, CameraPose


class ScanningController(QObject):
    """
    Scanning controller exposed to QML.
    
    Manages 3D scanning sessions with real-time tracking, point cloud
    accumulation, and provides live feedback to the UI.
    """
    
    # State signals
    stateChanged = Signal()
    scanningChanged = Signal()
    pausedChanged = Signal()
    
    # Progress signals
    frameCountChanged = Signal()
    keyframeCountChanged = Signal()
    pointCountChanged = Signal()
    statsChanged = Signal()
    
    # Frame preview signals
    frameReady = Signal(QImage)  # RGB preview from tracking
    
    # Pose signals
    poseChanged = Signal()  # Camera position/orientation updated
    
    # Event signals
    scanStarted = Signal()
    scanStopped = Signal()
    scanPaused = Signal()
    scanResumed = Signal()
    keyframeAdded = Signal(int)  # keyframe ID
    errorOccurred = Signal(str)
    
    # Mesh signals
    meshCountChanged = Signal()
    meshReady = Signal()  # Emitted when mesh extraction completes
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Session
        self._session: Optional[ScanSession] = None
        self._config: Optional[ScanConfig] = None
        
        # Current state cache (for QML bindings)
        self._current_pose: Optional[CameraPose] = None
        self._current_frame: Optional[TrackedFrame] = None
        
        # Stats update timer (throttle updates to UI)
        self._stats_timer = QTimer()
        self._stats_timer.timeout.connect(self._emit_stats_update)
        self._stats_timer.setInterval(200)  # 5 Hz stats updates
        
        logger.debug("ScanningController initialized")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(str, notify=stateChanged)
    def state(self) -> str:
        """Current scan state as string."""
        if self._session:
            return self._session.state.value
        return ScanState.IDLE.value
    
    @Property(bool, notify=scanningChanged)
    def isScanning(self) -> bool:
        """Whether actively scanning."""
        return self._session is not None and self._session.is_scanning
    
    @Property(bool, notify=pausedChanged)
    def isPaused(self) -> bool:
        """Whether scan is paused."""
        return self._session is not None and self._session.is_paused
    
    @Property(bool, notify=stateChanged)
    def hasSession(self) -> bool:
        """Whether a scan session exists."""
        return self._session is not None
    
    @Property(int, notify=frameCountChanged)
    def frameCount(self) -> int:
        """Total frames captured."""
        if self._session:
            return self._session.stats.total_frames
        return 0
    
    @Property(int, notify=frameCountChanged)
    def trackedFrameCount(self) -> int:
        """Frames with successful tracking."""
        if self._session:
            return self._session.stats.tracked_frames
        return 0
    
    @Property(int, notify=keyframeCountChanged)
    def keyframeCount(self) -> int:
        """Number of SLAM keyframes captured."""
        if self._session:
            return self._session.keyframe_count
        return 0
    
    @Property(int, notify=pointCountChanged)
    def pointCount(self) -> int:
        """Total points in accumulated point cloud."""
        if self._session:
            return self._session.point_count
        return 0
    
    @Property(float, notify=statsChanged)
    def frameRate(self) -> float:
        """Current frame rate."""
        if self._session:
            return self._session.stats.frame_rate
        return 0.0
    
    @Property(float, notify=statsChanged)
    def trackingSuccessRate(self) -> float:
        """Percentage of frames with successful tracking (0-1)."""
        if self._session:
            return self._session.stats.tracking_success_rate
        return 0.0
    
    @Property(float, notify=statsChanged)
    def scanDuration(self) -> float:
        """Scan duration in seconds."""
        if self._session:
            return self._session.stats.duration_seconds
        return 0.0
    
    # Mesh properties
    @Property(int, notify=meshCountChanged)
    def meshVertexCount(self) -> int:
        """Number of vertices in the current mesh."""
        if self._session:
            return self._session.mesh_vertex_count
        return 0
    
    @Property(int, notify=meshCountChanged)
    def meshTriangleCount(self) -> int:
        """Number of triangles in the current mesh."""
        if self._session:
            return self._session.mesh_triangle_count
        return 0
    
    @Property(bool, notify=stateChanged)
    def tsdfEnabled(self) -> bool:
        """Whether TSDF reconstruction is enabled."""
        if self._session:
            return self._session.tsdf_enabled
        return True  # Default is enabled
    
    @Property(bool, notify=meshReady)
    def hasMesh(self) -> bool:
        """Whether a mesh is available."""
        if self._session:
            return self._session.current_mesh is not None
        return False
    
    # Pose properties
    @Property(float, notify=poseChanged)
    def positionX(self) -> float:
        """Camera X position in meters."""
        if self._current_pose:
            return float(self._current_pose.position[0])
        return 0.0
    
    @Property(float, notify=poseChanged)
    def positionY(self) -> float:
        """Camera Y position in meters."""
        if self._current_pose:
            return float(self._current_pose.position[1])
        return 0.0
    
    @Property(float, notify=poseChanged)
    def positionZ(self) -> float:
        """Camera Z position in meters."""
        if self._current_pose:
            return float(self._current_pose.position[2])
        return 0.0
    
    @Property(str, notify=poseChanged)
    def trackingStatus(self) -> str:
        """Current tracking status string."""
        if self._current_pose:
            return self._current_pose.tracking_status.value
        return "not_started"
    
    # -------------------------------------------------------------------------
    # Slots (callable from QML)
    # -------------------------------------------------------------------------
    
    @Slot()
    def startScan(self) -> None:
        """Start a new scanning session with default config."""
        self.startScanWithConfig({})
    
    @Slot("QVariantMap")
    def startScanWithConfig(self, config_dict: dict) -> None:
        """
        Start a new scanning session with custom configuration.
        
        Args:
            config_dict: Configuration options:
                - outputDir: str - Directory to save scan data
                - voxelSize: float - Point cloud voxel size (default 0.005)
                - depthMin: float - Min depth in meters (default 0.1)
                - depthMax: float - Max depth in meters (default 3.0)
                - useSLAM: bool - Enable SLAM (default true)
        """
        if self._session and self._session.is_scanning:
            logger.warning("Scan already in progress")
            self.errorOccurred.emit("Scan already in progress")
            return
        
        logger.info(f"Starting scan with config: {config_dict}")
        
        try:
            # Build config from dict
            output_dir = config_dict.get("outputDir")
            
            self._config = ScanConfig(
                use_slam=config_dict.get("useSLAM", True),
                capture_depth=config_dict.get("captureDepth", True),
                voxel_size=config_dict.get("voxelSize", 0.005),
                depth_min=config_dict.get("depthMin", 0.1),
                depth_max=config_dict.get("depthMax", 3.0),
                min_keyframe_distance=config_dict.get("minKeyframeDistance", 0.02),
                keyframe_every_nth_frame=config_dict.get("keyframeEveryNthFrame", 4),
                # TSDF options
                enable_tsdf=config_dict.get("enableTSDF", True),
                tsdf_voxel_size=config_dict.get("tsdfVoxelSize", 0.005),
                tsdf_sdf_trunc=config_dict.get("tsdfTrunc", 0.04),
                tsdf_integrate_every_n_frames=config_dict.get("tsdfIntegrateEveryNFrames", 1),
                # Output options
                output_dir=Path(output_dir) if output_dir else None,
                save_point_clouds=bool(output_dir),
                save_mesh=config_dict.get("saveMesh", bool(output_dir)),
            )
            
            # Create session
            self._session = ScanSession(config=self._config)
            
            # Set up callbacks
            self._session.on_state_change = self._on_state_change
            self._session.on_frame = self._on_frame
            self._session.on_keyframe = self._on_keyframe
            
            # Start scanning
            device_id = config_dict.get("deviceId")
            if not self._session.start(device_id):
                self.errorOccurred.emit("Failed to start scanning")
                self._session = None
                return
            
            # Start stats timer
            self._stats_timer.start()
            
            self.stateChanged.emit()
            self.scanningChanged.emit()
            self.scanStarted.emit()
            
        except Exception as e:
            logger.error(f"Failed to start scan: {e}", exc_info=True)
            self.errorOccurred.emit(f"Failed to start scan: {e}")
            self._session = None
    
    @Slot()
    def stopScan(self) -> None:
        """Stop the current scanning session."""
        if not self._session:
            return
        
        # Only stop if actually scanning or paused (avoid duplicate stop calls)
        if not self._session.is_scanning and not self._session.is_paused:
            logger.debug("Scan already stopped or stopping, ignoring duplicate stopScan call")
            return
        
        logger.info("Stopping scan")
        
        # Log stats before stopping
        stats = self._session.stats
        logger.info(f"Scan stats: {stats.total_frames} frames, {stats.tracked_frames} tracked, "
                    f"tracking rate: {stats.tracking_success_rate*100:.1f}%")
        
        # Log TSDF stats if available
        if self._session.tsdf_enabled and hasattr(self._session, '_tsdf_engine') and self._session._tsdf_engine:
            tsdf_stats = self._session._tsdf_engine.stats
            logger.info(f"TSDF stats: {tsdf_stats.frames_integrated} frames integrated, "
                        f"{tsdf_stats.active_voxels} active voxels")
        
        self._stats_timer.stop()
        self._session.stop()
        
        # Log mesh info
        if self._session.current_mesh:
            mesh = self._session.current_mesh
            logger.info(f"Mesh extracted: {len(mesh.vertices)} vertices, {len(mesh.triangles)} triangles")
        else:
            logger.warning("No mesh was extracted - check TSDF frame integration")
        
        self.stateChanged.emit()
        self.scanningChanged.emit()
        self.scanStopped.emit()
        
        # Final stats emit
        self._emit_stats_update()
    
    @Slot()
    def pauseScan(self) -> None:
        """Pause the current scan."""
        if self._session and self._session.pause():
            self.stateChanged.emit()
            self.pausedChanged.emit()
            self.scanPaused.emit()
    
    @Slot()
    def resumeScan(self) -> None:
        """Resume a paused scan."""
        if self._session and self._session.resume():
            self.stateChanged.emit()
            self.pausedChanged.emit()
            self.scanResumed.emit()
    
    @Slot()
    def cancelScan(self) -> None:
        """Cancel and discard the current scan."""
        if self._session:
            logger.info("Cancelling scan")
            self._stats_timer.stop()
            self._session.cancel()
            self._session = None
            self._current_pose = None
            self._current_frame = None
            
            self.stateChanged.emit()
            self.scanningChanged.emit()
    
    @Slot(str, result=bool)
    def savePointCloud(self, path: str) -> bool:
        """
        Save the accumulated point cloud to file.
        
        Args:
            path: Output file path (.ply, .pcd, etc.)
            
        Returns:
            True if saved successfully
        """
        if not self._session:
            self.errorOccurred.emit("No scan session")
            return False
        
        return self._session.save_point_cloud(path)
    
    @Slot(str, result=bool)
    def saveMesh(self, path: str) -> bool:
        """
        Save the reconstructed mesh to file.
        
        Args:
            path: Output file path (.ply, .obj, .stl, .glb)
            
        Returns:
            True if saved successfully
        """
        if not self._session:
            self.errorOccurred.emit("No scan session")
            return False
        
        if not self._session.tsdf_enabled:
            self.errorOccurred.emit("TSDF reconstruction not enabled")
            return False
        
        success = self._session.save_mesh(path)
        if success:
            logger.info(f"Mesh saved to {path}")
        else:
            self.errorOccurred.emit("Failed to save mesh")
        return success
    
    @Slot(result=bool)
    def extractMesh(self) -> bool:
        """
        Extract mesh from TSDF volume.
        
        Returns:
            True if mesh was extracted successfully
        """
        if not self._session:
            self.errorOccurred.emit("No scan session")
            return False
        
        if not self._session.tsdf_enabled:
            self.errorOccurred.emit("TSDF reconstruction not enabled")
            return False
        
        mesh = self._session.extract_mesh()
        if mesh is not None:
            self.meshCountChanged.emit()
            self.meshReady.emit()
            logger.info(f"Mesh extracted: {len(mesh.vertices)} vertices, {len(mesh.triangles)} triangles")
            return True
        return False
    
    @Slot(result="QVariantMap")
    def getStats(self) -> dict:
        """Get current scan statistics as dictionary."""
        if not self._session:
            return {}
        
        stats = self._session.stats
        return stats.to_dict()
    
    def getMesh(self):
        """
        Get the current mesh from the scan session.
        
        Returns:
            open3d.geometry.TriangleMesh or None
        """
        if self._session:
            return self._session.current_mesh
        return None
    
    def getPointCloud(self):
        """
        Get the current point cloud from the scan session.
        
        Returns:
            open3d.geometry.PointCloud or None
        """
        if self._session:
            return self._session.get_open3d_cloud()
        return None
    
    @Slot(result="QVariantList")
    def getBounds(self) -> list:
        """
        Get scan bounding box.
        
        Returns:
            List of [minX, minY, minZ, maxX, maxY, maxZ] or empty if no data
        """
        if not self._session:
            return []
        
        stats = self._session.stats
        if stats.bounds_min and stats.bounds_max:
            return stats.bounds_min + stats.bounds_max
        return []
    
    # -------------------------------------------------------------------------
    # Cleanup
    # -------------------------------------------------------------------------
    
    def cleanup(self) -> None:
        """Clean up resources before shutdown."""
        logger.debug("ScanningController cleanup")
        
        self._stats_timer.stop()
        
        if self._session:
            if self._session.is_scanning or self._session.is_paused:
                self._session.stop()
            self._session = None
    
    # -------------------------------------------------------------------------
    # Internal callbacks
    # -------------------------------------------------------------------------
    
    def _on_state_change(self, state: ScanState) -> None:
        """Handle scan state change."""
        logger.debug(f"Scan state: {state.value}")
        self.stateChanged.emit()
        
        if state == ScanState.SCANNING:
            self.scanningChanged.emit()
        elif state == ScanState.PAUSED:
            self.pausedChanged.emit()
    
    def _on_frame(self, frame: TrackedFrame) -> None:
        """Handle new tracked frame."""
        self._current_frame = frame
        
        # Update pose
        if frame.pose:
            self._current_pose = frame.pose
            self.poseChanged.emit()
        
        # Emit frame count (throttled by Qt's signal coalescing)
        self.frameCountChanged.emit()
        
        # Convert to QImage for preview
        if frame.rgb is not None:
            rgb = frame.rgb
            height, width = rgb.shape[:2]
            channels = rgb.shape[2] if len(rgb.shape) > 2 else 1
            
            if channels == 3:
                bytes_per_line = channels * width
                qimage = QImage(
                    rgb.data.tobytes(), width, height, bytes_per_line,
                    QImage.Format.Format_RGB888
                )
                self.frameReady.emit(qimage.copy())
    
    def _on_keyframe(self, keyframe: KeyframeData) -> None:
        """Handle new SLAM keyframe."""
        logger.debug(f"Keyframe {keyframe.id}: {keyframe.point_count} points")
        
        self.keyframeCountChanged.emit()
        self.pointCountChanged.emit()
        self.keyframeAdded.emit(keyframe.id)
    
    def _emit_stats_update(self) -> None:
        """Emit stats update to UI."""
        if self._session:
            self.statsChanged.emit()
            self.pointCountChanged.emit()
            self.meshCountChanged.emit()

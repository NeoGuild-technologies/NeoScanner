"""
Reconstruction controller for 3D reconstruction pipeline.
"""

from pathlib import Path
from typing import Optional, List
from PySide6.QtCore import QObject, Property, Signal, Slot, QThread
from loguru import logger

from core.reconstruction import (
    PhotogrammetryEngine,
    KeyframeSelector,
    KeyframeResult,
    ReconstructionStage,
    ReconstructionProgress,
    ReconstructionOutput,
    ImageInput,
)
from core.processing import (
    ExportFormat,
    ExportOptions,
    export_mesh,
    batch_export,
)
from models import (
    ReconstructionConfig,
    ReconstructionEngine,
    QualityPreset,
    SessionStatus,
    KeyframeInfo,
    ReconstructionResult,
)


class ReconstructionWorker(QObject):
    """Worker for running reconstruction in background thread."""
    
    progressChanged = Signal(dict)
    finished = Signal(dict)  # ReconstructionOutput as dict
    error = Signal(str)
    
    def __init__(
        self,
        images: List[ImageInput],
        output_dir: Path,
        config: ReconstructionConfig,
    ):
        super().__init__()
        self._images = images
        self._output_dir = output_dir
        self._config = config
        self._engine: Optional[PhotogrammetryEngine] = None
        self._cancelled = False
    
    @Slot()
    def run(self) -> None:
        """Run reconstruction."""
        try:
            self._engine = PhotogrammetryEngine(self._config)
            self._engine.set_progress_callback(self._on_progress)
            
            output = self._engine.reconstruct(self._images, self._output_dir)
            
            self.finished.emit(self._output_to_dict(output))
            
        except Exception as e:
            logger.error(f"Reconstruction failed: {e}")
            self.error.emit(str(e))
    
    def cancel(self) -> None:
        """Request cancellation."""
        self._cancelled = True
        if self._engine:
            self._engine.cancel()
    
    def _on_progress(self, progress: ReconstructionProgress) -> None:
        """Handle progress update."""
        self.progressChanged.emit({
            "stage": progress.stage.value,
            "stageProgress": progress.stage_progress,
            "overallProgress": progress.overall_progress,
            "message": progress.message,
            "imagesProcessed": progress.images_processed,
            "totalImages": progress.total_images,
            "pointsGenerated": progress.points_generated,
            "facesGenerated": progress.faces_generated,
        })
    
    def _output_to_dict(self, output: ReconstructionOutput) -> dict:
        """Convert output to dict."""
        return {
            "success": output.success,
            "errorMessage": output.error_message,
            "pointCloudPath": str(output.point_cloud_path) if output.point_cloud_path else None,
            "meshPath": str(output.mesh_path) if output.mesh_path else None,
            "texturedMeshPath": str(output.textured_mesh_path) if output.textured_mesh_path else None,
            "pointCount": output.point_count,
            "vertexCount": output.vertex_count,
            "faceCount": output.face_count,
            "durationSeconds": output.duration_seconds,
        }


class ReconstructionController(QObject):
    """
    Reconstruction controller exposed to QML.
    
    Handles:
    - Keyframe selection from captured frames
    - 3D reconstruction pipeline
    - Export to various formats
    """
    
    # Signals
    keyframesChanged = Signal()
    reconstructionStarted = Signal()
    reconstructionProgress = Signal(dict)
    reconstructionFinished = Signal(dict)
    reconstructionError = Signal(str)
    exportFinished = Signal(dict)
    
    def __init__(self, project_controller=None, parent=None):
        super().__init__(parent)
        self._project_controller = project_controller
        
        self._keyframes: List[KeyframeResult] = []
        self._is_reconstructing = False
        self._worker: Optional[ReconstructionWorker] = None
        self._worker_thread: Optional[QThread] = None
        
        self._current_progress: dict = {}
        
        logger.debug("ReconstructionController initialized")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(list, notify=keyframesChanged)
    def keyframes(self) -> list:
        """List of keyframes for QML."""
        return [
            {
                "frameIndex": kf.frame_index,
                "path": str(kf.path),
                "sharpness": kf.sharpness,
                "brightness": kf.brightness,
                "contrast": kf.contrast,
                "qualityScore": kf.quality_score,
                "featureCount": kf.feature_count,
                "selected": kf.selected,
            }
            for kf in self._keyframes
        ]
    
    @Property(int, notify=keyframesChanged)
    def keyframeCount(self) -> int:
        """Number of selected keyframes."""
        return len([kf for kf in self._keyframes if kf.selected])
    
    @Property(int, notify=keyframesChanged)
    def totalFrameCount(self) -> int:
        """Total number of analyzed frames."""
        return len(self._keyframes)
    
    @Property(bool, notify=reconstructionStarted)
    def isReconstructing(self) -> bool:
        """Whether reconstruction is in progress."""
        return self._is_reconstructing
    
    @Property(dict, notify=reconstructionProgress)
    def progress(self) -> dict:
        """Current reconstruction progress."""
        return self._current_progress
    
    # -------------------------------------------------------------------------
    # Keyframe Selection Slots
    # -------------------------------------------------------------------------
    
    @Slot(str, int, int)
    def analyzeFrames(
        self,
        frames_dir: str,
        min_spacing: int = 5,
        target_frames: int = 50,
    ) -> None:
        """
        Analyze frames in a directory and select keyframes.
        
        Args:
            frames_dir: Directory containing captured frames
            min_spacing: Minimum frame spacing
            target_frames: Target number of keyframes
        """
        logger.info(f"Analyzing frames in: {frames_dir}")
        
        frames_path = Path(frames_dir)
        if not frames_path.exists():
            self.reconstructionError.emit(f"Directory not found: {frames_dir}")
            return
        
        # Find all image files
        image_extensions = {".jpg", ".jpeg", ".png", ".bmp"}
        image_paths = sorted([
            p for p in frames_path.iterdir()
            if p.suffix.lower() in image_extensions
        ])
        
        if not image_paths:
            self.reconstructionError.emit("No images found in directory")
            return
        
        logger.info(f"Found {len(image_paths)} images")
        
        # Create selector and analyze
        selector = KeyframeSelector(
            min_spacing_frames=min_spacing,
            target_frames=target_frames,
        )
        
        self._keyframes = selector.select_from_paths(image_paths)
        self.keyframesChanged.emit()
        
        logger.info(f"Selected {self.keyframeCount} keyframes")
    
    @Slot(int, bool)
    def setKeyframeSelected(self, frame_index: int, selected: bool) -> None:
        """Toggle keyframe selection."""
        for kf in self._keyframes:
            if kf.frame_index == frame_index:
                kf.selected = selected
                self.keyframesChanged.emit()
                break
    
    @Slot()
    def clearKeyframes(self) -> None:
        """Clear all keyframes."""
        self._keyframes = []
        self.keyframesChanged.emit()
    
    # -------------------------------------------------------------------------
    # Reconstruction Slots
    # -------------------------------------------------------------------------
    
    @Slot(str)
    def startReconstruction(self, quality: str = "medium") -> None:
        """
        Start 3D reconstruction on selected keyframes.
        
        Args:
            quality: Quality preset (preview, low, medium, high, ultra)
        """
        if self._is_reconstructing:
            logger.warning("Reconstruction already in progress")
            return
        
        selected_keyframes = [kf for kf in self._keyframes if kf.selected]
        if len(selected_keyframes) < 3:
            self.reconstructionError.emit("Need at least 3 selected keyframes")
            return
        
        # Get output directory from project controller
        output_dir = None
        if self._project_controller:
            output_dir = self._project_controller.get_current_session_output_path()
        
        if output_dir is None:
            output_dir = Path.home() / "NeoScanner" / "temp_output"
            output_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"Starting reconstruction with {len(selected_keyframes)} keyframes")
        
        # Create config from preset
        try:
            preset = QualityPreset(quality)
        except ValueError:
            preset = QualityPreset.MEDIUM
        
        config = ReconstructionConfig.from_preset(preset)
        
        # Create image inputs
        images = self._create_image_inputs(selected_keyframes)
        
        # Start worker thread
        self._worker = ReconstructionWorker(images, output_dir, config)
        self._worker_thread = QThread()
        self._worker.moveToThread(self._worker_thread)
        
        self._worker_thread.started.connect(self._worker.run)
        self._worker.progressChanged.connect(self._on_progress)
        self._worker.finished.connect(self._on_finished)
        self._worker.error.connect(self._on_error)
        
        self._is_reconstructing = True
        self.reconstructionStarted.emit()
        
        # Update session status
        if self._project_controller:
            self._project_controller.update_session_status(SessionStatus.PROCESSING)
        
        self._worker_thread.start()
    
    @Slot()
    def cancelReconstruction(self) -> None:
        """Cancel ongoing reconstruction."""
        if self._worker:
            logger.info("Cancelling reconstruction")
            self._worker.cancel()
    
    # -------------------------------------------------------------------------
    # Export Slots
    # -------------------------------------------------------------------------
    
    @Slot(str, str, bool)
    def exportModel(
        self,
        mesh_path: str,
        output_path: str,
        simplify: bool = False,
    ) -> None:
        """
        Export mesh to specified format.
        
        Args:
            mesh_path: Path to input mesh
            output_path: Path for output file
            simplify: Whether to simplify for web
        """
        logger.info(f"Exporting mesh to: {output_path}")
        
        options = ExportOptions(
            simplify_for_web=simplify,
            include_vertex_colors=True,
        )
        
        result = export_mesh(Path(mesh_path), Path(output_path), options)
        
        self.exportFinished.emit({
            "success": result.success,
            "outputPath": str(result.output_path) if result.output_path else None,
            "errorMessage": result.error_message,
            "fileSizeBytes": result.file_size_bytes,
            "vertexCount": result.vertex_count,
            "faceCount": result.face_count,
        })
    
    @Slot(str, str)
    def exportAllFormats(self, mesh_path: str, output_dir: str) -> None:
        """Export mesh to all common formats."""
        logger.info(f"Exporting to all formats in: {output_dir}")
        
        formats = [
            ExportFormat.GLB,
            ExportFormat.PLY,
            ExportFormat.OBJ,
        ]
        
        results = batch_export(
            Path(mesh_path),
            Path(output_dir),
            formats,
            base_name="model",
        )
        
        # Emit result for each format
        for fmt, result in results.items():
            self.exportFinished.emit({
                "format": fmt.value,
                "success": result.success,
                "outputPath": str(result.output_path) if result.output_path else None,
                "errorMessage": result.error_message,
            })
    
    # -------------------------------------------------------------------------
    # Internal methods
    # -------------------------------------------------------------------------
    
    def _create_image_inputs(self, keyframes: List[KeyframeResult]) -> List[ImageInput]:
        """Create ImageInput list from keyframes."""
        import cv2
        
        images = []
        for kf in keyframes:
            # Read image to get dimensions
            img = cv2.imread(str(kf.path))
            if img is None:
                continue
            
            h, w = img.shape[:2]
            
            # Estimate intrinsics if not known
            fx = fy = w * 0.9  # ~60 degree FOV estimate
            cx, cy = w / 2, h / 2
            
            images.append(ImageInput(
                path=kf.path,
                width=w,
                height=h,
                fx=fx,
                fy=fy,
                cx=cx,
                cy=cy,
            ))
        
        return images
    
    def _on_progress(self, progress: dict) -> None:
        """Handle progress update from worker."""
        self._current_progress = progress
        self.reconstructionProgress.emit(progress)
    
    def _on_finished(self, result: dict) -> None:
        """Handle reconstruction finished."""
        self._is_reconstructing = False
        self._cleanup_worker()
        
        # Update session status
        if self._project_controller:
            if result.get("success"):
                self._project_controller.update_session_status(SessionStatus.RECONSTRUCTED)
            else:
                self._project_controller.update_session_status(SessionStatus.FAILED)
        
        self.reconstructionFinished.emit(result)
        logger.info(f"Reconstruction finished: success={result.get('success')}")
    
    def _on_error(self, error: str) -> None:
        """Handle reconstruction error."""
        self._is_reconstructing = False
        self._cleanup_worker()
        
        if self._project_controller:
            self._project_controller.update_session_status(SessionStatus.FAILED)
        
        self.reconstructionError.emit(error)
        logger.error(f"Reconstruction error: {error}")
    
    def _cleanup_worker(self) -> None:
        """Clean up worker thread."""
        if self._worker_thread:
            self._worker_thread.quit()
            self._worker_thread.wait(2000)
            self._worker_thread = None
            self._worker = None

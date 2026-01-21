"""
Abstract reconstruction engine interface.

All reconstruction engines (photogrammetry, depth fusion, neural) implement this interface.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, List, Callable, Any
from datetime import datetime
import numpy as np
from numpy.typing import NDArray

from models.reconstruction import ReconstructionConfig, ReconstructionEngine


class ReconstructionStage(str, Enum):
    """Stages of reconstruction pipeline."""
    INITIALIZING = "initializing"
    LOADING_IMAGES = "loading_images"
    FEATURE_EXTRACTION = "feature_extraction"
    FEATURE_MATCHING = "feature_matching"
    SPARSE_RECONSTRUCTION = "sparse_reconstruction"
    DENSE_RECONSTRUCTION = "dense_reconstruction"
    MESHING = "meshing"
    TEXTURING = "texturing"
    POST_PROCESSING = "post_processing"
    EXPORTING = "exporting"
    COMPLETED = "completed"
    FAILED = "failed"


@dataclass
class ReconstructionProgress:
    """Progress information for reconstruction."""
    stage: ReconstructionStage
    stage_progress: float = 0.0  # 0-1 progress within stage
    overall_progress: float = 0.0  # 0-1 overall progress
    message: str = ""
    images_processed: int = 0
    total_images: int = 0
    points_generated: int = 0
    faces_generated: int = 0
    elapsed_seconds: float = 0.0
    estimated_remaining_seconds: Optional[float] = None


@dataclass
class ReconstructionOutput:
    """Output from reconstruction."""
    success: bool
    error_message: Optional[str] = None
    
    # Output files
    point_cloud_path: Optional[Path] = None
    mesh_path: Optional[Path] = None
    textured_mesh_path: Optional[Path] = None
    
    # Statistics
    point_count: int = 0
    vertex_count: int = 0
    face_count: int = 0
    texture_resolution: Optional[tuple[int, int]] = None
    
    # Quality metrics
    reprojection_error_mean: Optional[float] = None
    reprojection_error_std: Optional[float] = None
    coverage_percentage: Optional[float] = None
    
    # Timing
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    @property
    def duration_seconds(self) -> Optional[float]:
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None


@dataclass
class ImageInput:
    """Input image for reconstruction."""
    path: Path
    width: int
    height: int
    
    # Camera intrinsics
    fx: float
    fy: float
    cx: float
    cy: float
    distortion: Optional[tuple[float, ...]] = None
    
    # Optional depth (for RGBD)
    depth_path: Optional[Path] = None
    depth_scale: float = 1000.0  # depth units per meter
    
    # Optional known pose
    rotation: Optional[NDArray[np.float64]] = None  # 3x3
    translation: Optional[NDArray[np.float64]] = None  # 3x1
    
    @property
    def has_depth(self) -> bool:
        return self.depth_path is not None
    
    @property
    def has_pose(self) -> bool:
        return self.rotation is not None and self.translation is not None


ProgressCallback = Callable[[ReconstructionProgress], None]


class ReconstructionEngineBase(ABC):
    """
    Abstract base class for reconstruction engines.
    
    Implementations:
    - PhotogrammetryEngine: RGB-only structure from motion
    - DepthFusionEngine: RGBD TSDF fusion
    - NeuralEngine: NeRF/3DGS (future)
    """
    
    def __init__(self, config: ReconstructionConfig):
        self._config = config
        self._progress_callback: Optional[ProgressCallback] = None
        self._cancelled = False
        self._current_progress = ReconstructionProgress(
            stage=ReconstructionStage.INITIALIZING
        )
    
    @property
    @abstractmethod
    def engine_type(self) -> ReconstructionEngine:
        """Return the engine type."""
        pass
    
    @property
    @abstractmethod
    def supports_depth(self) -> bool:
        """Whether this engine can use depth data."""
        pass
    
    @property
    @abstractmethod
    def requires_depth(self) -> bool:
        """Whether this engine requires depth data."""
        pass
    
    @property
    def config(self) -> ReconstructionConfig:
        """Get current configuration."""
        return self._config
    
    @property
    def is_cancelled(self) -> bool:
        """Whether reconstruction has been cancelled."""
        return self._cancelled
    
    def set_progress_callback(self, callback: Optional[ProgressCallback]) -> None:
        """Set callback for progress updates."""
        self._progress_callback = callback
    
    def cancel(self) -> None:
        """Request cancellation of reconstruction."""
        self._cancelled = True
    
    @abstractmethod
    def reconstruct(
        self,
        images: List[ImageInput],
        output_dir: Path,
    ) -> ReconstructionOutput:
        """
        Run reconstruction on input images.
        
        Args:
            images: List of input images with intrinsics
            output_dir: Directory to write output files
            
        Returns:
            ReconstructionOutput with results and file paths
        """
        pass
    
    def _report_progress(
        self,
        stage: ReconstructionStage,
        stage_progress: float = 0.0,
        message: str = "",
        **kwargs
    ) -> None:
        """Report progress to callback."""
        # Calculate overall progress based on stage
        stage_weights = {
            ReconstructionStage.INITIALIZING: 0.0,
            ReconstructionStage.LOADING_IMAGES: 0.05,
            ReconstructionStage.FEATURE_EXTRACTION: 0.15,
            ReconstructionStage.FEATURE_MATCHING: 0.25,
            ReconstructionStage.SPARSE_RECONSTRUCTION: 0.40,
            ReconstructionStage.DENSE_RECONSTRUCTION: 0.70,
            ReconstructionStage.MESHING: 0.85,
            ReconstructionStage.TEXTURING: 0.92,
            ReconstructionStage.POST_PROCESSING: 0.97,
            ReconstructionStage.EXPORTING: 0.99,
            ReconstructionStage.COMPLETED: 1.0,
            ReconstructionStage.FAILED: 1.0,
        }
        
        base_progress = stage_weights.get(stage, 0.0)
        # Find next stage weight
        stages = list(stage_weights.keys())
        stage_idx = stages.index(stage) if stage in stages else 0
        next_weight = stage_weights.get(
            stages[stage_idx + 1] if stage_idx + 1 < len(stages) else stage,
            base_progress
        )
        stage_range = next_weight - base_progress
        overall = base_progress + (stage_progress * stage_range)
        
        self._current_progress = ReconstructionProgress(
            stage=stage,
            stage_progress=stage_progress,
            overall_progress=overall,
            message=message,
            **kwargs
        )
        
        if self._progress_callback:
            self._progress_callback(self._current_progress)
    
    def _check_cancelled(self) -> bool:
        """Check if cancelled and report if so."""
        if self._cancelled:
            self._report_progress(
                ReconstructionStage.FAILED,
                message="Reconstruction cancelled by user"
            )
            return True
        return False

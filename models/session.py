"""
Session model - A single scanning/capture session within a project.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List, Dict, Any
from uuid import UUID, uuid4

from pydantic import BaseModel, Field

# Import CaptureSourceType from capture layer (single source of truth)
from core.capture.base import CaptureSourceType


class SessionStatus(str, Enum):
    """Session status."""
    CAPTURING = "capturing"
    CAPTURED = "captured"
    PROCESSING = "processing"
    RECONSTRUCTED = "reconstructed"
    FAILED = "failed"


class KeyframeInfo(BaseModel):
    """Information about a selected keyframe."""
    frame_index: int
    timestamp: float
    rgb_path: Path
    depth_path: Optional[Path] = None
    sharpness_score: float = 0.0
    coverage_score: float = 0.0
    selected: bool = True  # Can be manually deselected
    
    # Camera pose (if estimated)
    pose_rotation: Optional[List[float]] = None  # 3x3 flattened
    pose_translation: Optional[List[float]] = None  # 3x1


class CaptureMetadata(BaseModel):
    """Metadata about the capture."""
    source_type: CaptureSourceType
    source_name: str
    source_id: Optional[str] = None
    
    # Resolution and timing
    rgb_resolution: tuple[int, int]
    depth_resolution: Optional[tuple[int, int]] = None
    fps: float
    
    # Camera intrinsics
    intrinsics_fx: float
    intrinsics_fy: float
    intrinsics_cx: float
    intrinsics_cy: float
    distortion_coeffs: Optional[List[float]] = None
    
    # Totals
    total_frames: int = 0
    duration_seconds: float = 0.0


class ReconstructionResult(BaseModel):
    """Result of 3D reconstruction."""
    engine: str  # e.g., "photogrammetry", "depth_fusion"
    started_at: datetime
    completed_at: Optional[datetime] = None
    success: bool = False
    error_message: Optional[str] = None
    
    # Output files
    point_cloud_path: Optional[Path] = None
    mesh_path: Optional[Path] = None
    textured_mesh_path: Optional[Path] = None
    
    # Stats
    point_count: int = 0
    face_count: int = 0
    vertex_count: int = 0
    
    # Quality metrics
    reprojection_error: Optional[float] = None
    coverage_percentage: Optional[float] = None


class Session(BaseModel):
    """
    A scanning session within a project.
    
    A session represents a single capture+reconstruction workflow:
    1. Capture frames from a source
    2. Select keyframes
    3. Run reconstruction
    4. Export results
    """
    id: UUID = Field(default_factory=uuid4)
    project_id: UUID
    name: str
    description: str = ""
    status: SessionStatus = SessionStatus.CAPTURING
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    modified_at: datetime = Field(default_factory=datetime.now)
    
    # Filesystem paths (relative to project)
    session_path: Optional[Path] = None
    raw_frames_path: Optional[Path] = None  # Raw captured frames
    keyframes_path: Optional[Path] = None  # Selected keyframes
    output_path: Optional[Path] = None  # Reconstruction outputs
    
    # Capture info
    capture_metadata: Optional[CaptureMetadata] = None
    
    # Keyframes
    keyframes: List[KeyframeInfo] = Field(default_factory=list)
    
    # Reconstruction results
    reconstructions: List[ReconstructionResult] = Field(default_factory=list)
    
    # User notes
    notes: str = ""
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Path: str,
            UUID: str,
        }
    
    @property
    def keyframe_count(self) -> int:
        """Number of keyframes."""
        return len([kf for kf in self.keyframes if kf.selected])
    
    @property
    def has_depth(self) -> bool:
        """Whether session has depth data."""
        if self.capture_metadata:
            return self.capture_metadata.source_type in (
                CaptureSourceType.OAK_RGBD,
            )
        return False
    
    @property
    def latest_reconstruction(self) -> Optional[ReconstructionResult]:
        """Get the most recent reconstruction result."""
        if self.reconstructions:
            return self.reconstructions[-1]
        return None
    
    @property
    def has_successful_reconstruction(self) -> bool:
        """Whether any reconstruction succeeded."""
        return any(r.success for r in self.reconstructions)
    
    def add_keyframe(self, keyframe: KeyframeInfo) -> None:
        """Add a keyframe."""
        self.keyframes.append(keyframe)
        self.modified_at = datetime.now()
    
    def add_reconstruction(self, result: ReconstructionResult) -> None:
        """Add a reconstruction result."""
        self.reconstructions.append(result)
        if result.success:
            self.status = SessionStatus.RECONSTRUCTED
        self.modified_at = datetime.now()
    
    def touch(self) -> None:
        """Update modified timestamp."""
        self.modified_at = datetime.now()

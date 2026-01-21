"""
NeoScanner Models - Data types and schemas

Pydantic models for projects, sessions, and reconstruction configuration.
"""

from .project import Project, ProjectStatus, ProjectSettings
from .session import (
    Session,
    SessionStatus,
    CaptureSourceType,
    KeyframeInfo,
    CaptureMetadata,
    ReconstructionResult,
)
from .reconstruction import (
    ReconstructionConfig,
    ReconstructionEngine,
    QualityPreset,
    PhotogrammetryConfig,
    DepthFusionConfig,
    NeuralConfig,
)

__all__ = [
    # Project
    "Project",
    "ProjectStatus",
    "ProjectSettings",
    # Session
    "Session",
    "SessionStatus",
    "CaptureSourceType",
    "KeyframeInfo",
    "CaptureMetadata",
    "ReconstructionResult",
    # Reconstruction
    "ReconstructionConfig",
    "ReconstructionEngine",
    "QualityPreset",
    "PhotogrammetryConfig",
    "DepthFusionConfig",
    "NeuralConfig",
]

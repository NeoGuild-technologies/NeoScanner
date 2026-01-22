"""
3D reconstruction pipelines.

Engines:
- Photogrammetry: RGB-only structure from motion
- TSDF: RGBD depth fusion using Truncated Signed Distance Functions
- Neural: NeRF/3DGS (future)
"""

from .base import (
    ReconstructionEngineBase,
    ReconstructionStage,
    ReconstructionProgress,
    ReconstructionOutput,
    ImageInput,
)
from .photogrammetry import PhotogrammetryEngine, KeyframeSelector, KeyframeResult
from .tsdf import TSDFEngine, TSDFConfig, TSDFStats, IntegrationResult

__all__ = [
    # Base
    "ReconstructionEngineBase",
    "ReconstructionStage",
    "ReconstructionProgress",
    "ReconstructionOutput",
    "ImageInput",
    # Photogrammetry
    "PhotogrammetryEngine",
    "KeyframeSelector",
    "KeyframeResult",
    # TSDF
    "TSDFEngine",
    "TSDFConfig",
    "TSDFStats",
    "IntegrationResult",
]

"""
3D reconstruction pipelines.

Engines:
- Photogrammetry: RGB-only structure from motion
- Depth Fusion: RGBD TSDF fusion (future)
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
]

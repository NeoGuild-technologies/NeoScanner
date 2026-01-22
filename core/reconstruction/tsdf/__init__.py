"""
TSDF (Truncated Signed Distance Function) reconstruction module.

Provides real-time depth fusion using Open3D's ScalableTSDFVolume
for incremental 3D reconstruction from RGB-D frames.
"""

from .types import TSDFConfig, TSDFStats, IntegrationResult
from .engine import TSDFEngine

__all__ = [
    "TSDFConfig",
    "TSDFStats",
    "IntegrationResult",
    "TSDFEngine",
]

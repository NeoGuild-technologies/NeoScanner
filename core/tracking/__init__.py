"""
6-DoF pose tracking module.

Provides real-time camera pose estimation using Visual-Inertial Odometry (VIO)
and SLAM (Simultaneous Localization and Mapping).

Implementations:
- SpectacularPipeline: Spectacular AI SDK integration for OAK-D cameras
"""

from .types import (
    CameraPose,
    TrackedFrame,
    KeyframeData,
    MapUpdate,
    TrackingStatus,
)
from .base import TrackingProvider

__all__ = [
    # Types
    "CameraPose",
    "TrackedFrame",
    "KeyframeData",
    "MapUpdate",
    "TrackingStatus",
    # Base
    "TrackingProvider",
]

# Spectacular AI support is optional
try:
    from .spectacular import SpectacularPipeline, SPECTACULAR_AVAILABLE
    __all__.extend(["SpectacularPipeline", "SPECTACULAR_AVAILABLE"])
except ImportError:
    SPECTACULAR_AVAILABLE = False
    __all__.append("SPECTACULAR_AVAILABLE")

"""
Spectacular AI SDK integration for OAK-D cameras.

Provides real-time VIO (Visual-Inertial Odometry) and SLAM tracking
using the Spectacular AI SDK.
"""

try:
    import spectacularAI
    SPECTACULAR_AVAILABLE = True
except ImportError:
    SPECTACULAR_AVAILABLE = False

if SPECTACULAR_AVAILABLE:
    from .pipeline import SpectacularPipeline

__all__ = ["SPECTACULAR_AVAILABLE"]

if SPECTACULAR_AVAILABLE:
    __all__.append("SpectacularPipeline")

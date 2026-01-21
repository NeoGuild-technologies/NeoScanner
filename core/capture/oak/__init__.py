"""
OAK-D Pro capture source (optional).

Requires: pip install depthai

Provides:
- RGB + depth streaming
- Device calibration reading
- AI-assisted capture features (Phase OAK-2)
"""

try:
    import depthai
    DEPTHAI_AVAILABLE = True
except ImportError:
    DEPTHAI_AVAILABLE = False

if DEPTHAI_AVAILABLE:
    from .device import OakDevice, OakDeviceInfo, enumerate_oak_devices
    from .capture import OakCapture, OakCaptureConfig, OakCaptureMode
    from .calibration import OakCalibration
    
    __all__ = [
        "OakDevice",
        "OakDeviceInfo",
        "OakCapture",
        "OakCaptureConfig",
        "OakCaptureMode",
        "OakCalibration",
        "enumerate_oak_devices",
        "DEPTHAI_AVAILABLE",
    ]
else:
    __all__ = ["DEPTHAI_AVAILABLE"]

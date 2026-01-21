"""
OAK-D Pro device management.
"""

from dataclasses import dataclass
from typing import Optional, List
from enum import Enum
from loguru import logger

import depthai as dai


class OakDeviceType(str, Enum):
    """Known OAK device types."""
    OAK_D = "OAK-D"
    OAK_D_LITE = "OAK-D-Lite"
    OAK_D_PRO = "OAK-D-Pro"
    OAK_D_PRO_POE = "OAK-D-Pro-PoE"
    OAK_D_S2 = "OAK-D-S2"
    OAK_D_W = "OAK-D-W"
    OAK_1 = "OAK-1"
    UNKNOWN = "Unknown"


@dataclass
class OakDeviceInfo:
    """Information about an OAK device."""
    mxid: str  # Unique device ID
    name: str
    device_type: OakDeviceType
    state: str
    has_depth: bool = True
    has_imu: bool = False
    has_ir_illuminator: bool = False
    has_ir_dot_projector: bool = False


def enumerate_oak_devices() -> List[OakDeviceInfo]:
    """
    Enumerate all connected OAK devices.
    
    Returns:
        List of OakDeviceInfo for each connected device.
    """
    devices = []
    
    try:
        for device_info in dai.Device.getAllAvailableDevices():
            # depthai 2.x uses getMxId()
            try:
                mxid = device_info.getMxId()
            except:
                mxid = getattr(device_info, 'deviceId', str(device_info))
            
            # Get device name and state
            raw_name = getattr(device_info, 'name', '')
            state = device_info.state.name if hasattr(device_info.state, 'name') else str(device_info.state)
            platform = getattr(device_info, 'platform', None)
            
            # Determine device type - depthai 3.x returns firmware version as name
            # so we need to infer type from platform or connect to get board info
            device_type = OakDeviceType.OAK_D  # Default to OAK-D
            has_imu = False
            has_ir_illuminator = False
            has_ir_dot_projector = False
            
            # Check if raw_name contains useful info (older API)
            name_upper = raw_name.upper()
            if "PRO" in name_upper:
                device_type = OakDeviceType.OAK_D_PRO
                has_imu = True
                has_ir_illuminator = True
                has_ir_dot_projector = True
            elif "LITE" in name_upper:
                device_type = OakDeviceType.OAK_D_LITE
            elif "S2" in name_upper:
                device_type = OakDeviceType.OAK_D_S2
                has_imu = True
            elif "OAK-D-W" in name_upper:
                device_type = OakDeviceType.OAK_D_W
            elif "OAK-1" in name_upper:
                device_type = OakDeviceType.OAK_1
            
            # Build a display name
            # If raw_name looks like a version (e.g., "3.6.3"), use device type
            if raw_name and not raw_name[0].isdigit():
                display_name = raw_name
            else:
                display_name = f"{device_type.value} ({mxid[:8]})"
            
            devices.append(OakDeviceInfo(
                mxid=mxid,
                name=display_name,
                device_type=device_type,
                state=state,
                has_depth=device_type != OakDeviceType.OAK_1,
                has_imu=has_imu,
                has_ir_illuminator=has_ir_illuminator,
                has_ir_dot_projector=has_ir_dot_projector,
            ))
            
    except Exception as e:
        logger.warning(f"Error enumerating OAK devices: {e}")
    
    return devices


class OakDevice:
    """
    OAK device connection manager.
    
    Example:
        device = OakDevice()
        if device.connect():
            calibration = device.get_calibration()
            # Use device...
            device.disconnect()
    """
    
    def __init__(self, mxid: Optional[str] = None):
        """
        Initialize OAK device manager.
        
        Args:
            mxid: Specific device ID to connect to, or None for first available
        """
        self._target_mxid = mxid
        self._device: Optional[dai.Device] = None
        self._device_info: Optional[OakDeviceInfo] = None
        self._pipeline: Optional[dai.Pipeline] = None
    
    @property
    def is_connected(self) -> bool:
        """Whether device is connected."""
        return self._device is not None
    
    @property
    def device_info(self) -> Optional[OakDeviceInfo]:
        """Get connected device info."""
        return self._device_info
    
    @property
    def mxid(self) -> Optional[str]:
        """Get connected device MXID."""
        return self._device_info.mxid if self._device_info else None
    
    @property
    def native_device(self) -> Optional[dai.Device]:
        """Get native DepthAI device object."""
        return self._device
    
    def connect(self, pipeline: Optional[dai.Pipeline] = None) -> bool:
        """
        Connect to OAK device.
        
        Args:
            pipeline: DepthAI pipeline to start, or None for basic connection
            
        Returns:
            True if successful
        """
        if self.is_connected:
            logger.warning("Already connected to a device")
            return True
        
        try:
            # Find device
            available = enumerate_oak_devices()
            
            if not available:
                logger.error("No OAK devices found")
                return False
            
            # Find specific device or use first
            target = None
            for info in available:
                if self._target_mxid is None or info.mxid == self._target_mxid:
                    target = info
                    break
            
            if target is None:
                logger.error(f"Device not found: {self._target_mxid}")
                return False
            
            # Connect - depthai 3.x API
            try:
                if pipeline:
                    self._device = dai.Device(pipeline, target.mxid)
                    self._pipeline = pipeline
                else:
                    self._device = dai.Device(target.mxid)
            except TypeError:
                # Fallback for older depthai API
                if pipeline:
                    self._device = dai.Device(pipeline, dai.DeviceInfo(target.mxid))
                    self._pipeline = pipeline
                else:
                    self._device = dai.Device(dai.DeviceInfo(target.mxid))
            
            self._device_info = target
            
            logger.info(f"Connected to OAK device: {target.name} (MxId: {target.mxid})")
            return True
            
        except Exception as e:
            logger.error(f"Failed to connect to OAK device: {e}")
            self._device = None
            self._device_info = None
            return False
    
    def disconnect(self) -> None:
        """Disconnect from device."""
        if self._device is not None:
            try:
                self._device.close()
            except Exception as e:
                logger.warning(f"Error closing device: {e}")
            
            logger.info(f"Disconnected from OAK device: {self._device_info.name}")
            self._device = None
            self._device_info = None
            self._pipeline = None
    
    def read_calibration(self):
        """
        Read calibration data from device.
        
        Returns:
            OakCalibration object, or None if failed
        """
        if not self.is_connected:
            logger.error("Not connected to device")
            return None
        
        try:
            from .calibration import OakCalibration
            calib_data = self._device.readCalibration()
            return OakCalibration.from_device_calibration(calib_data)
        except Exception as e:
            logger.error(f"Failed to read calibration: {e}")
            return None
    
    def __enter__(self):
        """Context manager entry."""
        self.connect()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit."""
        self.disconnect()

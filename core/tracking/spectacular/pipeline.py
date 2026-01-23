"""
Spectacular AI SDK pipeline integration.

Provides real-time VIO (Visual-Inertial Odometry) and SLAM tracking
using Spectacular AI with OAK-D cameras.
"""

import logging
import threading
import queue
from typing import Optional, Dict, Any
from pathlib import Path

import numpy as np
from numpy.typing import NDArray

try:
    import spectacularAI
    from spectacularAI import depthai as sai_depthai
    import depthai as dai
    SPECTACULAR_AVAILABLE = True
except ImportError:
    SPECTACULAR_AVAILABLE = False

from core.capture.base import CameraIntrinsics
from ..base import TrackingProvider
from ..types import (
    CameraPose,
    TrackedFrame,
    KeyframeData,
    MapUpdate,
    TrackingStatus,
)

logger = logging.getLogger(__name__)


class SpectacularPipeline(TrackingProvider):
    """
    Spectacular AI VIO/SLAM integration for OAK-D cameras.
    
    Uses the Spectacular AI SDK to provide real-time 6-DoF pose tracking
    with optional SLAM for loop closure and map building.
    
    Features:
    - Real-time VIO using OAK-D's stereo cameras and IMU
    - Optional SLAM with loop closure detection
    - Dense depth from stereo matching
    - Point cloud generation from keyframes
    
    Usage:
        pipeline = SpectacularPipeline(use_slam=True)
        pipeline.set_frame_callback(on_frame)
        pipeline.start()
        
        # ... wait for callbacks or poll get_frame() ...
        
        pipeline.stop()
    """
    
    def __init__(
        self,
        use_slam: bool = True,
        use_depth: bool = True,
        internal_rgb: bool = True,
        keyframe_point_cloud: bool = True,
        keyframe_every_nth_frame: int = 6,
    ):
        """
        Initialize Spectacular AI pipeline.
        
        Args:
            use_slam: Enable SLAM for loop closure (default: True)
            use_depth: Capture depth frames (default: True)
            internal_rgb: Use internal RGB camera vs external (default: True)
            keyframe_point_cloud: Generate point clouds for keyframes (default: True)
            keyframe_every_nth_frame: Capture keyframe candidate every N frames (default: 6)
        """
        super().__init__()
        
        if not SPECTACULAR_AVAILABLE:
            raise ImportError(
                "Spectacular AI SDK not available. "
                "Install with: pip install spectacularAI[full]"
            )
        
        self._use_slam = use_slam
        self._use_depth = use_depth
        self._internal_rgb = internal_rgb
        self._keyframe_point_cloud = keyframe_point_cloud
        self._keyframe_every_nth_frame = keyframe_every_nth_frame
        
        # Pipeline state
        self._pipeline: Optional[Any] = None  # sai_depthai.Pipeline
        self._session: Optional[Any] = None   # VIO session
        self._device: Optional[dai.Device] = None
        self._running = False
        self._device_id: Optional[str] = None
        
        # Thread-safe data storage
        self._lock = threading.Lock()
        self._current_pose: Optional[CameraPose] = None
        self._current_frame: Optional[TrackedFrame] = None
        self._frame_queue: queue.Queue[TrackedFrame] = queue.Queue(maxsize=10)
        
        # Frame counter
        self._frame_index = 0
        
        # SLAM data
        self._keyframes: Dict[int, KeyframeData] = {}
        self._keyframe_id_counter = 0
        
        # Mapper output storage (for deferred processing)
        # The callback just stores the latest output; processing happens in main loop
        self._mapper_output_lock = threading.Lock()
        self._latest_mapper_output: Optional[Any] = None
        self._last_processed_mapper_output: Optional[Any] = None
        self._processed_keyframe_ids: set = set()
        
        # Intrinsics (set during start)
        self._intrinsics: Optional[CameraIntrinsics] = None
    
    # -------------------------------------------------------------------------
    # Abstract method implementations
    # -------------------------------------------------------------------------
    
    def start(self, device_id: Optional[str] = None) -> bool:
        """
        Start tracking session with OAK-D camera.
        
        Args:
            device_id: Optional OAK-D device MxId
            
        Returns:
            True if started successfully
        """
        if self._running:
            logger.warning("Pipeline already running")
            return True
        
        try:
            self._device_id = device_id
            self._set_status(TrackingStatus.INITIALIZING)
            
            # Configure Spectacular AI
            config = sai_depthai.Configuration()
            config.useSlam = self._use_slam
            config.useFeatureTracker = True
            config.keyframeCandidateEveryNthFrame = self._keyframe_every_nth_frame
            
            # Create depthai pipeline first
            dai_pipeline = dai.Pipeline()
            
            # Create Spectacular AI pipeline with mapper callback for keyframes
            if self._use_slam:
                self._pipeline = sai_depthai.Pipeline(
                    dai_pipeline, 
                    config,
                    self._on_mapper_output
                )
            else:
                self._pipeline = sai_depthai.Pipeline(dai_pipeline, config)
            
            # Configure depth confidence if needed
            if self._use_depth and self._pipeline.stereo is not None:
                self._pipeline.stereo.setConfidenceThreshold(200)
            
            logger.info("Starting Spectacular AI pipeline...")
            
            # Connect to device and start session
            if device_id:
                device_info = dai.DeviceInfo(device_id)
                self._device = dai.Device(dai_pipeline, device_info)
            else:
                self._device = dai.Device(dai_pipeline)
            
            # Start VIO session with device
            self._session = self._pipeline.startSession(self._device)
            
            # Try to get camera intrinsics from device calibration
            self._extract_intrinsics_from_device()
            
            self._running = True
            self._frame_index = 0
            
            # Start processing thread
            self._process_thread = threading.Thread(
                target=self._processing_loop,
                daemon=True,
                name="SpectacularPipeline-Process"
            )
            self._process_thread.start()
            
            logger.info("Spectacular AI pipeline started successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to start Spectacular AI pipeline: {e}")
            self._set_status(TrackingStatus.NOT_STARTED)
            self._running = False
            return False
    
    def stop(self) -> None:
        """Stop tracking session and release resources."""
        if not self._running:
            return
        
        logger.info("Stopping Spectacular AI pipeline...")
        self._running = False
        
        # Wait for processing thread to finish
        if hasattr(self, '_process_thread') and self._process_thread.is_alive():
            self._process_thread.join(timeout=2.0)
        
        # Close session
        if self._session is not None:
            try:
                self._session.close()
            except Exception as e:
                logger.warning(f"Error closing session: {e}")
            self._session = None
        
        # Close device
        if self._device is not None:
            try:
                self._device.close()
            except Exception as e:
                logger.warning(f"Error closing device: {e}")
            self._device = None
        
        self._pipeline = None
        self._set_status(TrackingStatus.NOT_STARTED)
        
        logger.info("Spectacular AI pipeline stopped")
    
    def get_pose(self) -> Optional[CameraPose]:
        """Get the current camera pose."""
        with self._lock:
            return self._current_pose
    
    def get_frame(self) -> Optional[TrackedFrame]:
        """
        Get the next tracked frame (blocking).
        
        Returns:
            TrackedFrame with RGB, depth, and pose, or None if stopped
        """
        if not self._running:
            return None
        
        try:
            return self._frame_queue.get(timeout=1.0)
        except queue.Empty:
            return None
    
    @property
    def is_running(self) -> bool:
        """Whether tracking session is active."""
        return self._running
    
    @property
    def has_slam(self) -> bool:
        """Whether SLAM is enabled."""
        return self._use_slam
    
    @property
    def has_depth(self) -> bool:
        """Whether depth data is available."""
        return self._use_depth
    
    # -------------------------------------------------------------------------
    # Optional method overrides
    # -------------------------------------------------------------------------
    
    def get_keyframes(self) -> Dict[int, KeyframeData]:
        """Get all current keyframes."""
        with self._lock:
            return dict(self._keyframes)
    
    def reset(self) -> None:
        """Reset tracking to initial state."""
        with self._lock:
            self._current_pose = None
            self._current_frame = None
            self._keyframes.clear()
            self._keyframe_id_counter = 0
            self._frame_index = 0
            
            # Clear frame queue
            while not self._frame_queue.empty():
                try:
                    self._frame_queue.get_nowait()
                except queue.Empty:
                    break
        
        # Clear mapper output state
        with self._mapper_output_lock:
            self._latest_mapper_output = None
            self._last_processed_mapper_output = None
        self._processed_keyframe_ids.clear()
        
        self._set_status(TrackingStatus.INITIALIZING)
    
    # -------------------------------------------------------------------------
    # Processing loop
    # -------------------------------------------------------------------------
    
    def _processing_loop(self) -> None:
        """Main processing loop - runs in separate thread."""
        logger.debug("Processing loop started")
        
        while self._running:
            try:
                if self._session is None:
                    break
                
                # Wait for VIO output with timeout
                if not self._session.hasOutput():
                    # Even if no VIO output, process any pending mapper output
                    if self._use_slam:
                        self._process_pending_mapper_output()
                    continue
                
                vio_output = self._session.getOutput()
                self._process_vio_output(vio_output)
                
                # Process any pending mapper output (deferred from callback)
                if self._use_slam:
                    self._process_pending_mapper_output()
                
            except Exception as e:
                if self._running:  # Only log if not shutting down
                    logger.error(f"Error in processing loop: {e}")
        
        logger.debug("Processing loop ended")
    
    def _process_vio_output(self, vio_output) -> None:
        """Process a VIO output from Spectacular AI."""
        # Convert to CameraPose
        pose = CameraPose.from_spectacular(vio_output)
        
        # Update status based on pose quality
        if pose.tracking_status == TrackingStatus.TRACKING:
            if self._status != TrackingStatus.TRACKING:
                self._set_status(TrackingStatus.TRACKING)
                logger.info("Tracking established")
        elif pose.tracking_status == TrackingStatus.LOST:
            if self._status != TrackingStatus.LOST:
                self._set_status(TrackingStatus.LOST)
                logger.warning("Tracking lost")
        
        # Update current pose
        with self._lock:
            self._current_pose = pose
        
        # Emit pose callback
        self._emit_pose(pose)
        
        # Try to get RGB and depth frames
        rgb_frame = None
        depth_frame = None
        
        # Get RGB frame from the session
        if hasattr(vio_output, 'getRgbFrame'):
            try:
                rgb_data = vio_output.getRgbFrame()
                if rgb_data is not None:
                    rgb_frame = np.array(rgb_data.toImage())
            except Exception as e:
                logger.debug(f"Could not get RGB frame: {e}")
        
        # Alternative: check for frame in output
        if rgb_frame is None and hasattr(vio_output, 'frame'):
            try:
                frame_data = vio_output.frame
                if frame_data is not None and hasattr(frame_data, 'image'):
                    rgb_frame = np.array(frame_data.image)
            except Exception as e:
                logger.debug(f"Could not get frame image: {e}")
        
        # Get depth if available
        if self._use_depth:
            has_get_depth = hasattr(vio_output, 'getDepthFrame')
            if has_get_depth:
                try:
                    depth_data = vio_output.getDepthFrame()
                    if depth_data is not None:
                        depth_frame = np.array(depth_data.toImage()).astype(np.float32)
                        # Convert from mm to meters if needed
                        if depth_frame.max() > 100:  # Likely in mm
                            depth_frame = depth_frame / 1000.0
                        if self._frame_index % 30 == 0:  # Log every 30th frame
                            logger.debug(f"Got depth frame: shape={depth_frame.shape}, range=[{depth_frame.min():.2f}, {depth_frame.max():.2f}]m")
                    else:
                        if self._frame_index % 30 == 0:
                            logger.debug("getDepthFrame() returned None")
                except Exception as e:
                    logger.debug(f"Could not get depth frame: {e}")
            else:
                if self._frame_index == 0:
                    logger.warning("VIO output has no getDepthFrame method - depth won't be available for TSDF")
        
        # If we have RGB, create TrackedFrame
        if rgb_frame is not None:
            # Ensure RGB format
            if len(rgb_frame.shape) == 2:
                # Grayscale - convert to RGB
                import cv2
                rgb_frame = cv2.cvtColor(rgb_frame, cv2.COLOR_GRAY2RGB)
            elif rgb_frame.shape[2] == 4:
                # RGBA - drop alpha
                rgb_frame = rgb_frame[:, :, :3]
            elif rgb_frame.shape[2] == 3:
                # Check if BGR (OpenCV format) - convert to RGB
                # Spectacular AI typically outputs RGB, but check anyway
                pass
            
            tracked_frame = TrackedFrame(
                frame_index=self._frame_index,
                timestamp=pose.timestamp,
                rgb=rgb_frame,
                depth=depth_frame,
                pose=pose,
                intrinsics=self._intrinsics,
            )
            
            self._frame_index += 1
            
            with self._lock:
                self._current_frame = tracked_frame
            
            # Add to queue (non-blocking)
            try:
                self._frame_queue.put_nowait(tracked_frame)
            except queue.Full:
                # Drop oldest frame
                try:
                    self._frame_queue.get_nowait()
                    self._frame_queue.put_nowait(tracked_frame)
                except queue.Empty:
                    pass
            
            # Emit frame callback
            self._emit_frame(tracked_frame)
        
        # Note: SLAM keyframes are handled via _on_mapper_output callback
    
    def _on_mapper_output(self, mapper_output) -> None:
        """
        Callback for SLAM mapper output - KEEP THIS LIGHTWEIGHT!
        
        This is called by Spectacular AI when the mapper produces updates.
        We only store the output here; actual processing happens in the main loop.
        
        Per Spectacular AI docs: "These objects are meant to be processed soon 
        after they are emitted and they must not be stored for extended periods."
        """
        # Just store the reference - don't process in callback
        with self._mapper_output_lock:
            self._latest_mapper_output = mapper_output
    
    def _process_pending_mapper_output(self) -> None:
        """
        Process pending mapper output in the main loop.
        
        This is called from the processing loop to handle mapper outputs
        that were queued by the lightweight callback.
        """
        # Get latest output
        with self._mapper_output_lock:
            mapper_output = self._latest_mapper_output
            if mapper_output is None or mapper_output is self._last_processed_mapper_output:
                return
            self._last_processed_mapper_output = mapper_output
        
        try:
            kf_ids = list(mapper_output.updatedKeyFrames)
            logger.debug(f"Processing mapper output: {len(kf_ids)} updated keyframes")
            
            # Process only new keyframes (not already processed)
            new_kf_ids = []
            for kf_id in kf_ids:
                if kf_id not in self._processed_keyframe_ids:
                    self._process_mapper_keyframe(mapper_output.map, kf_id)
                    self._processed_keyframe_ids.add(kf_id)
                    new_kf_ids.append(kf_id)
            
            # Emit map update notification for new keyframes only
            if new_kf_ids:
                update = MapUpdate(
                    keyframe_ids=new_kf_ids,
                    map_point_ids=[],
                    is_final=mapper_output.finalMap,
                    loop_closure_detected=False,
                )
                self._emit_map_update(update)
                
        except Exception as e:
            logger.error(f"Error processing mapper output: {e}", exc_info=True)
    
    def _process_mapper_keyframe(self, slam_map, kf_id: int) -> None:
        """Process a SLAM keyframe from mapper output."""
        try:
            # keyFrames is a dictionary property
            kf = slam_map.keyFrames.get(kf_id)
            if kf is None:
                return
            
            # Get primary frame from keyframe's frameset
            frame_set = kf.frameSet
            if frame_set is None:
                return
            
            primary_frame = frame_set.primaryFrame
            if primary_frame is None:
                return
            
            # Get camera pose from primary frame
            camera_pose = primary_frame.cameraPose
            if camera_pose is None:
                return
            
            # Convert Spectacular AI CameraPose to our CameraPose
            pose = self._convert_camera_pose(camera_pose)
            
            # Get RGB image from primary frame
            rgb_frame = None
            depth_frame = None
            
            if primary_frame.image is not None:
                try:
                    rgb_frame = self._bitmap_to_rgb(primary_frame.image)
                except Exception as e:
                    logger.debug(f"Could not convert bitmap: {e}")
            
            # Try to get depth from depth frame in frameset
            if self._use_depth and hasattr(frame_set, 'depthFrame'):
                depth_frame_data = frame_set.depthFrame
                if depth_frame_data is not None and depth_frame_data.image is not None:
                    try:
                        depth_bitmap = depth_frame_data.image
                        depth_array = np.array(depth_bitmap.toArray(), dtype=np.float32)
                        scale = depth_frame_data.depthScale
                        if scale > 0:
                            depth_frame = depth_array.reshape(
                                (depth_bitmap.getHeight(), depth_bitmap.getWidth())
                            ) * scale
                    except Exception as e:
                        logger.debug(f"Could not get depth: {e}")
            
            if rgb_frame is None:
                # Can't create keyframe without image - create placeholder
                rgb_frame = np.zeros((480, 640, 3), dtype=np.uint8)
            
            # Create tracked frame for keyframe
            tracked_frame = TrackedFrame(
                frame_index=kf_id,
                timestamp=pose.timestamp,
                rgb=rgb_frame,
                depth=depth_frame,
                pose=pose,
                intrinsics=self._intrinsics,
            )
            
            # Also emit as regular frame
            self._frame_index += 1
            with self._lock:
                self._current_frame = tracked_frame
            
            # Add to queue (non-blocking)
            try:
                self._frame_queue.put_nowait(tracked_frame)
            except queue.Full:
                try:
                    self._frame_queue.get_nowait()
                    self._frame_queue.put_nowait(tracked_frame)
                except queue.Empty:
                    pass
            
            # Emit frame callback
            self._emit_frame(tracked_frame)
            
            # Get point cloud if requested
            point_cloud = None
            point_colors = None
            
            if self._keyframe_point_cloud and kf.pointCloud is not None:
                try:
                    pc = kf.pointCloud
                    if pc.size() > 0:
                        positions = []
                        colors = []
                        for i in range(pc.size()):
                            p = pc.getPosition(i)
                            positions.append([p.x, p.y, p.z])
                            if pc.hasColors():
                                c = pc.getRGB24(i)
                                colors.append([(c >> 16) & 0xFF, (c >> 8) & 0xFF, c & 0xFF])
                        
                        if positions:
                            point_cloud = np.array(positions, dtype=np.float32)
                            if colors:
                                point_colors = np.array(colors, dtype=np.uint8)
                except Exception as e:
                    logger.debug(f"Could not get point cloud: {e}")
            
            # Create keyframe data
            keyframe_data = KeyframeData(
                id=kf_id,
                frame=tracked_frame,
                point_cloud=point_cloud,
                point_colors=point_colors,
            )
            
            # Store and emit
            with self._lock:
                self._keyframes[kf_id] = keyframe_data
            
            self._emit_keyframe(keyframe_data)
            
        except Exception as e:
            logger.debug(f"Error processing keyframe {kf_id}: {e}")
    
    def _convert_camera_pose(self, sai_camera_pose) -> CameraPose:
        """Convert Spectacular AI CameraPose to our CameraPose."""
        pose = sai_camera_pose.pose
        
        position = np.array([
            pose.position.x,
            pose.position.y,
            pose.position.z,
        ], dtype=np.float64)
        
        orientation = np.array([
            pose.orientation.w,
            pose.orientation.x,
            pose.orientation.y,
            pose.orientation.z,
        ], dtype=np.float64)
        
        return CameraPose(
            timestamp=pose.time,
            position=position,
            orientation=orientation,
            tracking_status=TrackingStatus.TRACKING,
        )
    
    def _bitmap_to_rgb(self, bitmap) -> NDArray[np.uint8]:
        """
        Convert Spectacular AI Bitmap to RGB numpy array.
        
        Args:
            bitmap: spectacularAI.Bitmap object
            
        Returns:
            RGB image as (H, W, 3) uint8 array
        """
        width = bitmap.getWidth()
        height = bitmap.getHeight()
        color_format = bitmap.getColorFormat()
        
        # Get raw array
        data = np.array(bitmap.toArray(), dtype=np.uint8)
        
        # Handle different color formats
        # spectacularAI.ColorFormat: NONE, GRAY, GRAY16, RGB, RGBA
        format_name = str(color_format).split('.')[-1]
        
        if format_name == 'GRAY' or format_name == 'GRAY16':
            # Grayscale - reshape to 2D and convert to RGB
            gray = data.reshape((height, width))
            return np.stack([gray, gray, gray], axis=-1)
        elif format_name == 'RGB':
            # Already RGB
            return data.reshape((height, width, 3))
        elif format_name == 'RGBA':
            # RGBA - drop alpha channel
            return data.reshape((height, width, 4))[:, :, :3]
        else:
            # Unknown format - try to guess from data size
            total = len(data)
            if total == width * height:
                # Grayscale
                gray = data.reshape((height, width))
                return np.stack([gray, gray, gray], axis=-1)
            elif total == width * height * 3:
                return data.reshape((height, width, 3))
            elif total == width * height * 4:
                return data.reshape((height, width, 4))[:, :, :3]
            else:
                raise ValueError(f"Unknown bitmap format: {color_format}, size={total}")
    
    # -------------------------------------------------------------------------
    # Configuration
    # -------------------------------------------------------------------------
    
    def _extract_intrinsics_from_device(self) -> None:
        """
        Extract camera intrinsics from OAK device calibration.
        
        The Spectacular AI SDK uses the device's calibration internally,
        but we need it for TSDF integration. This extracts the RGB camera
        intrinsics from the device.
        """
        try:
            if self._device is None:
                return
            
            calibration = self._device.readCalibration()
            
            # Get RGB camera intrinsics (1920x1080 is typical OAK-D RGB resolution)
            # We'll use 640x480 as that's typically what Spectacular outputs
            # Try to get intrinsics for a reasonable resolution
            try:
                # First try the color camera socket
                intrinsics_matrix = calibration.getCameraIntrinsics(
                    dai.CameraBoardSocket.CAM_A,  # RGB camera
                    resizeWidth=640,
                    resizeHeight=480
                )
            except Exception:
                try:
                    # Fallback to RGB socket
                    intrinsics_matrix = calibration.getCameraIntrinsics(
                        dai.CameraBoardSocket.RGB,
                        resizeWidth=640,
                        resizeHeight=480
                    )
                except Exception:
                    logger.warning("Could not get RGB intrinsics from device calibration")
                    return
            
            # intrinsics_matrix is [[fx, 0, cx], [0, fy, cy], [0, 0, 1]]
            fx = intrinsics_matrix[0][0]
            fy = intrinsics_matrix[1][1]
            cx = intrinsics_matrix[0][2]
            cy = intrinsics_matrix[1][2]
            
            self._intrinsics = CameraIntrinsics(
                fx=fx,
                fy=fy,
                cx=cx,
                cy=cy,
                width=640,
                height=480,
            )
            
            logger.info(f"Extracted intrinsics from OAK-D: fx={fx:.1f}, fy={fy:.1f}, cx={cx:.1f}, cy={cy:.1f}")
            
        except Exception as e:
            logger.warning(f"Could not extract intrinsics from device: {e}")
            # Set reasonable defaults for OAK-D RGB camera at 640x480
            self._intrinsics = CameraIntrinsics(
                fx=410.0,  # Typical OAK-D RGB at 640x480
                fy=410.0,
                cx=320.0,
                cy=240.0,
                width=640,
                height=480,
            )
            logger.info("Using default OAK-D intrinsics")
    
    def set_intrinsics(self, intrinsics: CameraIntrinsics) -> None:
        """
        Set camera intrinsics (used for point cloud generation).
        
        Note: Spectacular AI uses its own calibration, but this can be
        used for additional processing.
        
        Args:
            intrinsics: Camera intrinsic parameters
        """
        self._intrinsics = intrinsics

"""
Capture controller for managing capture sources.

Provides QML interface to the camera-agnostic capture layer.
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QThread, QTimer
from PySide6.QtGui import QImage
from loguru import logger
import numpy as np

from core.capture import (
    CaptureSource,
    CaptureSourceType,
    CaptureFrame,
    CameraIntrinsics,
    WebcamCapture,
    VideoFileCapture,
    ImageFolderCapture,
)
from core.capture.base import enumerate_webcams, CaptureSourceInfo
from core.capture.frame_saver import FrameSaver


class CaptureWorker(QObject):
    """Worker for frame capture in separate thread."""
    
    frameReady = Signal(object)  # CaptureFrame
    finished = Signal()
    error = Signal(str)
    
    def __init__(self, source: CaptureSource):
        super().__init__()
        self._source = source
        self._running = False
    
    @Slot()
    def run(self) -> None:
        """Capture loop."""
        self._running = True
        while self._running and self._source.is_open:
            try:
                frame = self._source.read_frame()
                if frame is not None:
                    self.frameReady.emit(frame)
                elif not self._source.is_live:
                    # Non-live source exhausted
                    break
            except Exception as e:
                self.error.emit(str(e))
                break
        
        self.finished.emit()
    
    def stop(self) -> None:
        """Request stop."""
        self._running = False


class CaptureController(QObject):
    """
    Capture controller exposed to QML.
    
    Manages capture sources and provides frame streaming to the UI.
    """
    
    # Signals
    sourcesChanged = Signal()
    activeSourceChanged = Signal()
    capturingChanged = Signal()
    recordingChanged = Signal()
    recordedFrameCountChanged = Signal()
    frameReady = Signal(QImage)  # RGB preview image
    depthFrameReady = Signal(QImage)  # Depth preview (if available)
    fpsChanged = Signal()
    sourceOpened = Signal(str)  # Source name
    sourceClosed = Signal()
    recordingStarted = Signal(str)  # Output path
    recordingStopped = Signal(int)  # Frame count saved
    errorOccurred = Signal(str)
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._available_sources: List[CaptureSourceInfo] = []
        self._active_source: Optional[CaptureSource] = None
        self._active_source_info: Optional[CaptureSourceInfo] = None
        self._capturing = False
        self._recording = False
        self._fps = 0.0
        self._frame_count = 0
        self._recorded_frame_count = 0
        self._recording_frame_index = 0
        
        # Worker thread
        self._worker: Optional[CaptureWorker] = None
        self._worker_thread: Optional[QThread] = None
        
        # Frame saver for recording
        self._frame_saver: Optional[FrameSaver] = None
        
        # FPS calculation
        self._fps_timer = QTimer()
        self._fps_timer.timeout.connect(self._update_fps)
        
        logger.debug("CaptureController initialized")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(list, notify=sourcesChanged)
    def availableSources(self) -> list:
        """List of available capture sources for QML."""
        return [
            {
                "sourceType": s.source_type.value,
                "name": s.name,
                "deviceId": s.device_id or "",
                "resolution": f"{s.resolution[0]}x{s.resolution[1]}" if s.resolution else "",
                "hasDepth": s.has_depth,
                "description": s.description,
            }
            for s in self._available_sources
        ]
    
    @Property(str, notify=activeSourceChanged)
    def activeSourceType(self) -> str:
        """Type of active source."""
        if self._active_source:
            return self._active_source.source_type.value
        return ""
    
    @Property(str, notify=activeSourceChanged)
    def activeSourceName(self) -> str:
        """Name of active source."""
        if self._active_source_info:
            return self._active_source_info.name
        return ""
    
    @Property(bool, notify=activeSourceChanged)
    def hasActiveSource(self) -> bool:
        """Whether a source is currently active."""
        return self._active_source is not None and self._active_source.is_open
    
    @Property(bool, notify=activeSourceChanged)
    def hasDepth(self) -> bool:
        """Whether active source provides depth."""
        return self._active_source is not None and self._active_source.has_depth
    
    @Property(str, notify=activeSourceChanged)
    def oakDeviceId(self) -> str:
        """OAK device ID if active source is OAK-D, empty otherwise."""
        if self._active_source_info:
            source_type = self._active_source_info.source_type.value
            if source_type in ("oak_rgb", "oak_rgbd"):
                return self._active_source_info.device_id or ""
        return ""
    
    @Property(bool, notify=capturingChanged)
    def capturing(self) -> bool:
        """Whether actively capturing frames."""
        return self._capturing
    
    @Property(float, notify=fpsChanged)
    def fps(self) -> float:
        """Current capture frame rate."""
        return self._fps
    
    @Property(bool, notify=recordingChanged)
    def recording(self) -> bool:
        """Whether actively recording frames to disk."""
        return self._recording
    
    @Property(int, notify=recordedFrameCountChanged)
    def recordedFrameCount(self) -> int:
        """Number of frames recorded in current recording session."""
        return self._recorded_frame_count
    
    # -------------------------------------------------------------------------
    # Slots (callable from QML)
    # -------------------------------------------------------------------------
    
    @Slot()
    def refreshSources(self) -> None:
        """Scan for available capture sources."""
        logger.info("Scanning for capture sources...")
        self._available_sources = []
        
        # Enumerate webcams
        try:
            webcams = enumerate_webcams()
            self._available_sources.extend(webcams)
            logger.debug(f"Found {len(webcams)} webcam(s)")
        except Exception as e:
            logger.warning(f"Webcam enumeration failed: {e}")
        
        # Enumerate OAK devices
        try:
            from core.capture.oak import enumerate_oak_devices, DEPTHAI_AVAILABLE
            if DEPTHAI_AVAILABLE:
                oak_devices = enumerate_oak_devices()
                for device in oak_devices:
                    self._available_sources.append(CaptureSourceInfo(
                        source_type=CaptureSourceType.OAK_RGBD,
                        name=device.name,
                        device_id=device.mxid,
                        has_depth=device.has_depth,
                        description=f"{device.device_type.value} - {device.state}",
                    ))
                logger.debug(f"Found {len(oak_devices)} OAK device(s)")
        except ImportError:
            logger.debug("OAK-D support not available")
        except Exception as e:
            logger.warning(f"OAK enumeration failed: {e}")
        
        logger.info(f"Found {len(self._available_sources)} capture source(s)")
        self.sourcesChanged.emit()
        
        # Auto-open first OAK device if no source is currently active
        if not self._active_source or not self._active_source.is_open:
            oak_sources = [s for s in self._available_sources 
                          if s.source_type in (CaptureSourceType.OAK_RGB, CaptureSourceType.OAK_RGBD)]
            if oak_sources:
                logger.info(f"Auto-opening OAK device: {oak_sources[0].name}")
                self.openOakDevice(oak_sources[0].device_id or "", oak_sources[0].has_depth)
    
    @Slot(str, str)
    def openWebcam(self, device_id: str = "0", name: str = "Webcam") -> None:
        """Open a webcam capture source."""
        logger.info(f"Opening webcam: {device_id}")
        self._close_current()
        
        try:
            source = WebcamCapture(device_id=int(device_id))
            if source.open():
                self._set_active_source(source, CaptureSourceInfo(
                    source_type=CaptureSourceType.WEBCAM,
                    name=name,
                    device_id=device_id,
                ))
            else:
                self.errorOccurred.emit(f"Failed to open webcam {device_id}")
        except Exception as e:
            logger.error(f"Webcam open error: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot(str)
    def openVideoFile(self, path: str) -> None:
        """Open a video file capture source."""
        logger.info(f"Opening video: {path}")
        self._close_current()
        
        try:
            source = VideoFileCapture(Path(path))
            if source.open():
                self._set_active_source(source, CaptureSourceInfo(
                    source_type=CaptureSourceType.VIDEO_FILE,
                    name=Path(path).name,
                    fps=source.fps,
                ))
            else:
                self.errorOccurred.emit(f"Failed to open video: {path}")
        except Exception as e:
            logger.error(f"Video open error: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot(str)
    def openImageFolder(self, path: str) -> None:
        """Open an image folder capture source."""
        logger.info(f"Opening image folder: {path}")
        self._close_current()
        
        try:
            source = ImageFolderCapture(Path(path))
            if source.open():
                self._set_active_source(source, CaptureSourceInfo(
                    source_type=CaptureSourceType.IMAGE_FOLDER,
                    name=Path(path).name,
                ))
            else:
                self.errorOccurred.emit(f"Failed to open folder: {path}")
        except Exception as e:
            logger.error(f"Image folder open error: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot(str, bool)
    def openOakDevice(self, mxid: str = "", with_depth: bool = True) -> None:
        """Open an OAK-D capture source."""
        # Prevent opening if already have this source open
        if self._active_source and self._active_source.is_open:
            if self._active_source_info and self._active_source_info.source_type in (
                CaptureSourceType.OAK_RGB, CaptureSourceType.OAK_RGBD
            ):
                logger.debug("OAK device already open, skipping")
                return
        
        logger.info(f"Opening OAK device: {mxid or 'first available'}")
        self._close_current()
        
        try:
            from core.capture.oak import OakCapture, OakCaptureConfig, OakCaptureMode
            
            config = OakCaptureConfig(
                mode=OakCaptureMode.RGBD if with_depth else OakCaptureMode.RGB_ONLY
            )
            source = OakCapture(device_id=mxid or None, config=config)
            
            if source.open():
                device_info = source.device_info
                self._set_active_source(source, CaptureSourceInfo(
                    source_type=CaptureSourceType.OAK_RGBD if with_depth else CaptureSourceType.OAK_RGB,
                    name=device_info.name if device_info else "OAK Device",
                    device_id=device_info.mxid if device_info else mxid,
                    has_depth=with_depth,
                ))
                logger.info(f"OAK device opened successfully: {device_info.name if device_info else 'OAK'}")
            else:
                logger.error("Failed to open OAK device - source.open() returned False")
                self.errorOccurred.emit("Failed to open OAK device")
        except ImportError:
            logger.error("OAK-D support not installed")
            self.errorOccurred.emit("OAK-D support not installed (pip install depthai)")
        except Exception as e:
            logger.error(f"OAK open error: {e}", exc_info=True)
            self.errorOccurred.emit(str(e))
    
    @Slot()
    def closeSource(self) -> None:
        """Close the current capture source."""
        self._close_current()
    
    @Slot()
    def startCapture(self) -> None:
        """Start capturing frames."""
        if not self._active_source or not self._active_source.is_open:
            self.errorOccurred.emit("No source open")
            return
        
        if self._capturing:
            return
        
        # Create worker and thread
        self._worker = CaptureWorker(self._active_source)
        self._worker_thread = QThread()
        self._worker.moveToThread(self._worker_thread)
        
        # Connect signals - proper Qt thread cleanup pattern
        self._worker_thread.started.connect(self._worker.run)
        self._worker.frameReady.connect(self._on_frame_ready)
        self._worker.error.connect(self._on_worker_error)
        self._worker.finished.connect(self._worker_thread.quit)
        self._worker.finished.connect(self._on_worker_finished)
        self._worker_thread.finished.connect(self._worker.deleteLater)
        self._worker_thread.finished.connect(self._worker_thread.deleteLater)
        
        # Start
        self._worker_thread.start()
        self._capturing = True
        self._frame_count = 0
        self._fps_timer.start(1000)
        
        self.capturingChanged.emit()
        logger.info("Capture started")
    
    @Slot()
    def stopCapture(self) -> None:
        """Stop capturing frames."""
        if not self._capturing:
            return
            
        self._fps_timer.stop()
        
        # Stop recording first if active
        if self._recording:
            self.stopRecording()
        
        # Stop the worker first
        if self._worker:
            self._worker.stop()
        
        # Wait for thread to finish with proper cleanup
        if self._worker_thread:
            if self._worker_thread.isRunning():
                # Request thread to quit
                self._worker_thread.quit()
                # Wait for thread to quit gracefully
                if not self._worker_thread.wait(3000):
                    logger.warning("Worker thread did not stop in time, terminating")
                    self._worker_thread.terminate()
                    self._worker_thread.wait(1000)
        
        # Clear references (let deleteLater handle cleanup)
        self._worker_thread = None
        self._worker = None
        self._capturing = False
        self._fps = 0.0
        self.capturingChanged.emit()
        self.fpsChanged.emit()
        logger.info("Capture stopped")
    
    @Slot(int)
    def seekFrame(self, frame_index: int) -> None:
        """Seek to a specific frame (for non-live sources)."""
        if self._active_source and self._active_source.is_seekable:
            self._active_source.seek(frame_index)
    
    @Slot(str)
    def startRecording(self, output_path: str) -> None:
        """
        Start recording frames to disk.
        
        Args:
            output_path: Directory to save frames to (e.g., session raw path)
        """
        logger.info(f"startRecording called with output_path: {output_path}")
        logger.info(f"  _capturing: {self._capturing}, _recording: {self._recording}")
        
        if not self._capturing:
            logger.error("Cannot start recording - not capturing")
            self.errorOccurred.emit("Must be capturing to start recording")
            return
        
        if self._recording:
            logger.warning("Already recording")
            return
        
        if not output_path:
            logger.error("No output path provided")
            self.errorOccurred.emit("No output path provided for recording")
            return
        
        logger.info(f"Starting recording to: {output_path}")
        
        try:
            # Create and start frame saver
            self._frame_saver = FrameSaver(
                output_dir=Path(output_path),
                rgb_format="jpg",
                depth_format="png",
                jpg_quality=95,
            )
            self._frame_saver.start()
            
            self._recording = True
            self._recorded_frame_count = 0
            self._recording_frame_index = 0
            
            self.recordingChanged.emit()
            self.recordedFrameCountChanged.emit()
            self.recordingStarted.emit(output_path)
            
            logger.info("Recording started")
            
        except Exception as e:
            logger.error(f"Failed to start recording: {e}")
            self.errorOccurred.emit(f"Recording failed: {e}")
    
    @Slot()
    def stopRecording(self) -> None:
        """Stop recording frames."""
        if not self._recording:
            return
        
        logger.info("Stopping recording...")
        
        self._recording = False
        
        # Stop frame saver and wait for pending frames
        if self._frame_saver:
            self._frame_saver.stop()
            saved_count = self._frame_saver.saved_count
            error_count = self._frame_saver.error_count
            self._frame_saver = None
            
            logger.info(f"Recording stopped: {saved_count} frames saved, {error_count} errors")
        else:
            saved_count = self._recorded_frame_count
        
        self.recordingChanged.emit()
        self.recordingStopped.emit(saved_count)
    
    # -------------------------------------------------------------------------
    # Internal methods
    # -------------------------------------------------------------------------
    
    def _set_active_source(self, source: CaptureSource, info: CaptureSourceInfo) -> None:
        """Set the active source and emit signals."""
        self._active_source = source
        self._active_source_info = info
        self.activeSourceChanged.emit()
        self.sourceOpened.emit(info.name)
        logger.info(f"Opened source: {info.name} ({info.source_type.value})")
    
    def _close_current(self) -> None:
        """Close current source if any."""
        if self._capturing:
            self.stopCapture()
        
        if self._active_source:
            self._active_source.close()
            self._active_source = None
            self._active_source_info = None
            self.activeSourceChanged.emit()
            self.sourceClosed.emit()
    
    def _on_frame_ready(self, frame: CaptureFrame) -> None:
        """Handle new frame from worker."""
        self._frame_count += 1
        
        # Save frame if recording
        if self._recording and self._frame_saver:
            if self._frame_saver.save_frame(
                frame_index=self._recording_frame_index,
                rgb=frame.rgb,
                depth=frame.depth if frame.has_depth else None,
                timestamp=frame.timestamp,
                block=False,  # Don't block capture loop
            ):
                self._recording_frame_index += 1
                self._recorded_frame_count = self._frame_saver.saved_count
                self.recordedFrameCountChanged.emit()
        
        # Convert RGB to QImage
        rgb = frame.rgb
        if rgb is not None:
            height, width = rgb.shape[:2]
            channels = rgb.shape[2] if len(rgb.shape) > 2 else 1
            
            if channels == 3:
                bytes_per_line = channels * width
                rgb_image = QImage(
                    rgb.data.tobytes(), width, height, bytes_per_line, 
                    QImage.Format.Format_RGB888
                )
                self.frameReady.emit(rgb_image.copy())  # Copy for thread safety
        
        # Convert depth to QImage if available
        if frame.has_depth and frame.depth is not None:
            depth = frame.depth.astype(np.float32)
            # Normalize depth for display (0-10m range)
            depth_normalized = np.clip(depth / 10000.0 * 255, 0, 255).astype(np.uint8)
            height, width = depth_normalized.shape
            depth_image = QImage(
                depth_normalized.data.tobytes(), width, height, width,
                QImage.Format.Format_Grayscale8
            )
            self.depthFrameReady.emit(depth_image.copy())
    
    def _on_worker_error(self, error: str) -> None:
        """Handle worker error."""
        logger.error(f"Capture worker error: {error}")
        self.errorOccurred.emit(error)
    
    def _on_worker_finished(self) -> None:
        """Handle worker finished (for non-live sources)."""
        if not self._active_source or not self._active_source.is_live:
            logger.info("Capture source exhausted")
            self.stopCapture()
    
    def _update_fps(self) -> None:
        """Update FPS calculation."""
        self._fps = float(self._frame_count)
        self._frame_count = 0
        self.fpsChanged.emit()

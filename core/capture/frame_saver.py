"""
Asynchronous frame saving for capture sessions.

Saves RGB and depth frames to disk without blocking the capture loop.
"""

import queue
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
import cv2
import numpy as np
from loguru import logger


@dataclass
class FrameToSave:
    """Frame data to be saved."""
    frame_index: int
    rgb: np.ndarray
    depth: Optional[np.ndarray] = None
    timestamp: float = 0.0


class FrameSaver:
    """
    Async frame saver that writes frames to disk in a background thread.
    
    This prevents the capture loop from being blocked by disk I/O.
    
    Example:
        saver = FrameSaver(output_dir)
        saver.start()
        
        for frame in capture_source:
            saver.save_frame(frame.frame_index, frame.rgb, frame.depth)
        
        saver.stop()  # Waits for pending saves to complete
    """
    
    def __init__(
        self,
        output_dir: Path,
        rgb_format: str = "jpg",
        depth_format: str = "png",
        jpg_quality: int = 95,
        max_queue_size: int = 100,
    ):
        """
        Initialize frame saver.
        
        Args:
            output_dir: Directory to save frames to
            rgb_format: Format for RGB images (jpg, png)
            depth_format: Format for depth images (png for lossless)
            jpg_quality: JPEG quality (0-100)
            max_queue_size: Maximum frames to queue before blocking
        """
        self.output_dir = Path(output_dir)
        self.rgb_format = rgb_format
        self.depth_format = depth_format
        self.jpg_quality = jpg_quality
        
        self._queue: queue.Queue[Optional[FrameToSave]] = queue.Queue(maxsize=max_queue_size)
        self._thread: Optional[threading.Thread] = None
        self._running = False
        self._saved_count = 0
        self._error_count = 0
        
        # Create output directories
        self.rgb_dir = self.output_dir / "rgb"
        self.depth_dir = self.output_dir / "depth"
    
    @property
    def saved_count(self) -> int:
        """Number of frames successfully saved."""
        return self._saved_count
    
    @property
    def error_count(self) -> int:
        """Number of frames that failed to save."""
        return self._error_count
    
    @property
    def pending_count(self) -> int:
        """Number of frames waiting to be saved."""
        return self._queue.qsize()
    
    @property
    def is_running(self) -> bool:
        """Whether the saver is running."""
        return self._running
    
    def start(self) -> None:
        """Start the background saving thread."""
        if self._running:
            return
        
        # Create directories
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.rgb_dir.mkdir(exist_ok=True)
        self.depth_dir.mkdir(exist_ok=True)
        
        self._running = True
        self._saved_count = 0
        self._error_count = 0
        
        self._thread = threading.Thread(target=self._save_loop, daemon=True)
        self._thread.start()
        
        logger.info(f"Frame saver started: {self.output_dir}")
    
    def stop(self, timeout: float = 30.0) -> None:
        """
        Stop the saver and wait for pending frames.
        
        Args:
            timeout: Maximum time to wait for pending saves
        """
        if not self._running:
            return
        
        self._running = False
        
        # Signal thread to stop
        self._queue.put(None)
        
        if self._thread:
            self._thread.join(timeout=timeout)
            if self._thread.is_alive():
                logger.warning("Frame saver thread did not stop in time")
            self._thread = None
        
        logger.info(
            f"Frame saver stopped: {self._saved_count} saved, "
            f"{self._error_count} errors, {self._queue.qsize()} pending"
        )
    
    def save_frame(
        self,
        frame_index: int,
        rgb: np.ndarray,
        depth: Optional[np.ndarray] = None,
        timestamp: float = 0.0,
        block: bool = True,
    ) -> bool:
        """
        Queue a frame for saving.
        
        Args:
            frame_index: Frame number
            rgb: RGB image (HxWx3)
            depth: Depth image in mm (HxW uint16), optional
            timestamp: Frame timestamp
            block: Whether to block if queue is full
            
        Returns:
            True if frame was queued, False if queue full (when block=False)
        """
        if not self._running:
            return False
        
        frame = FrameToSave(
            frame_index=frame_index,
            rgb=rgb.copy(),  # Copy to avoid race conditions
            depth=depth.copy() if depth is not None else None,
            timestamp=timestamp,
        )
        
        try:
            self._queue.put(frame, block=block, timeout=1.0 if block else 0)
            return True
        except queue.Full:
            logger.warning(f"Frame saver queue full, dropping frame {frame_index}")
            return False
    
    def _save_loop(self) -> None:
        """Background thread that saves frames from the queue."""
        while True:
            try:
                frame = self._queue.get(timeout=1.0)
                
                if frame is None:
                    # Stop signal
                    break
                
                self._save_single_frame(frame)
                
            except queue.Empty:
                if not self._running:
                    break
            except Exception as e:
                logger.error(f"Frame saver error: {e}")
                self._error_count += 1
    
    def _save_single_frame(self, frame: FrameToSave) -> None:
        """Save a single frame to disk."""
        try:
            # Save RGB
            rgb_filename = f"frame_{frame.frame_index:06d}.{self.rgb_format}"
            rgb_path = self.rgb_dir / rgb_filename
            
            # Convert RGB to BGR for OpenCV
            bgr = cv2.cvtColor(frame.rgb, cv2.COLOR_RGB2BGR)
            
            if self.rgb_format == "jpg":
                cv2.imwrite(
                    str(rgb_path),
                    bgr,
                    [cv2.IMWRITE_JPEG_QUALITY, self.jpg_quality]
                )
            else:
                cv2.imwrite(str(rgb_path), bgr)
            
            # Save depth if available
            if frame.depth is not None:
                depth_filename = f"depth_{frame.frame_index:06d}.{self.depth_format}"
                depth_path = self.depth_dir / depth_filename
                cv2.imwrite(str(depth_path), frame.depth)
            
            self._saved_count += 1
            
        except Exception as e:
            logger.error(f"Failed to save frame {frame.frame_index}: {e}")
            self._error_count += 1
    
    def get_frame_paths(self) -> list:
        """Get list of saved frame paths (RGB only)."""
        if not self.rgb_dir.exists():
            return []
        
        paths = sorted(self.rgb_dir.glob(f"*.{self.rgb_format}"))
        return paths
    
    def get_depth_paths(self) -> list:
        """Get list of saved depth paths."""
        if not self.depth_dir.exists():
            return []
        
        paths = sorted(self.depth_dir.glob(f"*.{self.depth_format}"))
        return paths

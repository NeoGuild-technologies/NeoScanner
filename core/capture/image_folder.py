"""
Image folder capture source.
"""

from typing import Optional, List, Tuple
from pathlib import Path
import cv2
import numpy as np
from loguru import logger

from .base import (
    CaptureSource,
    CaptureFrame,
    CaptureSourceType,
    CameraIntrinsics,
)


class ImageFolderCapture(CaptureSource):
    """
    Capture from a folder of images.
    
    Images are loaded in sorted order (by filename).
    
    Example:
        with ImageFolderCapture("photos/") as images:
            print(f"Found {images.frame_count} images")
            for frame in images:
                process(frame.rgb)
    """
    
    SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".tiff", ".tif", ".webp"}
    
    def __init__(
        self,
        folder_path: Path | str,
        extensions: Optional[List[str]] = None,
        sort_key: Optional[callable] = None,
    ):
        """
        Initialize image folder capture.
        
        Args:
            folder_path: Path to folder containing images
            extensions: File extensions to include (default: common image formats)
            sort_key: Custom sort function for ordering images
        """
        self._path = Path(folder_path)
        self._extensions = set(extensions or self.SUPPORTED_EXTENSIONS)
        self._sort_key = sort_key
        
        self._images: List[Path] = []
        self._frame_index = 0
        self._intrinsics: Optional[CameraIntrinsics] = None
        self._is_open = False
    
    @property
    def source_type(self) -> CaptureSourceType:
        return CaptureSourceType.IMAGE_FOLDER
    
    @property
    def has_depth(self) -> bool:
        return False
    
    @property
    def is_open(self) -> bool:
        return self._is_open
    
    @property
    def frame_count(self) -> Optional[int]:
        return len(self._images) if self._is_open else None
    
    @property
    def is_seekable(self) -> bool:
        return True
    
    @property
    def path(self) -> Path:
        return self._path
    
    @property
    def image_paths(self) -> List[Path]:
        """Get list of image paths."""
        return self._images.copy()
    
    def open(self) -> bool:
        """Scan folder and prepare image list."""
        if not self._path.exists():
            logger.error(f"Folder not found: {self._path}")
            return False
        
        if not self._path.is_dir():
            logger.error(f"Not a directory: {self._path}")
            return False
        
        # Find all image files
        self._images = []
        for ext in self._extensions:
            self._images.extend(self._path.glob(f"*{ext}"))
            self._images.extend(self._path.glob(f"*{ext.upper()}"))
        
        if not self._images:
            logger.error(f"No images found in: {self._path}")
            return False
        
        # Sort images
        if self._sort_key:
            self._images.sort(key=self._sort_key)
        else:
            # Default: natural sort by filename
            self._images.sort(key=lambda p: p.name)
        
        # Read first image to get resolution
        first_img = cv2.imread(str(self._images[0]))
        if first_img is None:
            logger.error(f"Failed to read first image: {self._images[0]}")
            return False
        
        height, width = first_img.shape[:2]
        self._intrinsics = CameraIntrinsics.estimate_from_resolution(width, height)
        
        self._frame_index = 0
        self._is_open = True
        
        logger.info(
            f"Opened image folder: {self._path.name} "
            f"({len(self._images)} images, {width}x{height})"
        )
        return True
    
    def close(self) -> None:
        """Close image folder (just resets state)."""
        self._images = []
        self._frame_index = 0
        self._is_open = False
        logger.info(f"Closed image folder: {self._path.name}")
    
    def read_frame(self) -> Optional[CaptureFrame]:
        """Read next image."""
        if not self.is_open:
            return None
        
        if self._frame_index >= len(self._images):
            return None
        
        img_path = self._images[self._frame_index]
        bgr = cv2.imread(str(img_path))
        
        if bgr is None:
            logger.warning(f"Failed to read image: {img_path}")
            self._frame_index += 1
            return self.read_frame()  # Try next image
        
        # Convert BGR to RGB
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
        
        # Use file modification time as timestamp
        timestamp = img_path.stat().st_mtime
        
        frame = CaptureFrame(
            rgb=rgb,
            timestamp=timestamp,
            frame_index=self._frame_index,
            intrinsics=self._intrinsics,
        )
        
        self._frame_index += 1
        return frame
    
    def seek(self, frame_index: int) -> bool:
        """Seek to specific image index."""
        if not self.is_open:
            return False
        
        if frame_index < 0 or frame_index >= len(self._images):
            return False
        
        self._frame_index = frame_index
        return True
    
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        """Get estimated camera intrinsics."""
        return self._intrinsics
    
    def get_image_path(self, index: int) -> Optional[Path]:
        """Get path of image at index."""
        if not self.is_open or index < 0 or index >= len(self._images):
            return None
        return self._images[index]
    
    @staticmethod
    def find_image_folders(root: Path | str, min_images: int = 3) -> List[Path]:
        """
        Find folders containing images.
        
        Args:
            root: Root folder to search
            min_images: Minimum images required to consider a folder
            
        Returns:
            List of folder paths
        """
        root = Path(root)
        folders = []
        
        for folder in root.rglob("*"):
            if not folder.is_dir():
                continue
            
            # Count images in folder
            image_count = 0
            for ext in ImageFolderCapture.SUPPORTED_EXTENSIONS:
                image_count += len(list(folder.glob(f"*{ext}")))
                image_count += len(list(folder.glob(f"*{ext.upper()}")))
            
            if image_count >= min_images:
                folders.append(folder)
        
        return sorted(folders)

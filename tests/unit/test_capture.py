"""
Tests for capture sources.
"""

import pytest
import time
from pathlib import Path
import numpy as np

from core.capture import (
    CaptureSource,
    CaptureFrame,
    CaptureSourceType,
    CameraIntrinsics,
    VideoFileCapture,
    ImageFolderCapture,
)
from core.capture.base import CaptureSourceInfo, enumerate_webcams
from core.capture.frame_saver import FrameSaver, FrameToSave


class TestCameraIntrinsics:
    """Tests for CameraIntrinsics."""
    
    def test_create_intrinsics(self):
        """Test creating camera intrinsics."""
        intrinsics = CameraIntrinsics(
            width=1920,
            height=1080,
            fx=1400.0,
            fy=1400.0,
            cx=960.0,
            cy=540.0,
        )
        
        assert intrinsics.width == 1920
        assert intrinsics.height == 1080
        assert intrinsics.fx == 1400.0
    
    def test_to_matrix(self):
        """Test converting intrinsics to 3x3 matrix."""
        intrinsics = CameraIntrinsics(
            width=1920,
            height=1080,
            fx=1400.0,
            fy=1400.0,
            cx=960.0,
            cy=540.0,
        )
        
        K = intrinsics.to_matrix()
        
        assert K.shape == (3, 3)
        assert K[0, 0] == 1400.0  # fx
        assert K[1, 1] == 1400.0  # fy
        assert K[0, 2] == 960.0   # cx
        assert K[1, 2] == 540.0   # cy
        assert K[2, 2] == 1.0
    
    def test_estimate_from_resolution(self):
        """Test estimating intrinsics from resolution."""
        intrinsics = CameraIntrinsics.estimate_from_resolution(1920, 1080)
        
        assert intrinsics.width == 1920
        assert intrinsics.height == 1080
        assert intrinsics.cx == 960.0  # width / 2
        assert intrinsics.cy == 540.0  # height / 2
        assert intrinsics.fx > 0
        assert intrinsics.fy > 0


class TestCaptureFrame:
    """Tests for CaptureFrame."""
    
    def test_create_frame(self):
        """Test creating a capture frame."""
        rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        
        frame = CaptureFrame(
            rgb=rgb,
            timestamp=1.0,
            frame_index=0,
        )
        
        assert frame.resolution == (640, 480)
        assert not frame.has_depth
        assert frame.timestamp == 1.0
    
    def test_frame_with_depth(self):
        """Test frame with depth data."""
        rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        depth = np.ones((480, 640), dtype=np.uint16) * 1000  # 1 meter
        
        frame = CaptureFrame(
            rgb=rgb,
            timestamp=1.0,
            frame_index=0,
            depth=depth,
        )
        
        assert frame.has_depth
        depth_m = frame.depth_meters()
        assert depth_m is not None
        assert np.allclose(depth_m, 1.0)


class TestCaptureSourceType:
    """Tests for CaptureSourceType enum."""
    
    def test_enum_values(self):
        """Test all expected enum values exist."""
        assert CaptureSourceType.WEBCAM.value == "webcam"
        assert CaptureSourceType.VIDEO_FILE.value == "video_file"
        assert CaptureSourceType.IMAGE_FOLDER.value == "image_folder"
        assert CaptureSourceType.OAK_RGB.value == "oak_rgb"
        assert CaptureSourceType.OAK_RGBD.value == "oak_rgbd"


class TestCaptureSourceInfo:
    """Tests for CaptureSourceInfo."""
    
    def test_create_info(self):
        """Test creating capture source info."""
        info = CaptureSourceInfo(
            source_type=CaptureSourceType.WEBCAM,
            name="Test Webcam",
            device_id="0",
            resolution=(1920, 1080),
            fps=30.0,
        )
        
        assert info.name == "Test Webcam"
        assert info.source_type == CaptureSourceType.WEBCAM
        assert not info.has_depth


class TestVideoFileCapture:
    """Tests for VideoFileCapture."""
    
    def test_supported_extensions(self):
        """Test supported file extensions."""
        assert ".mp4" in VideoFileCapture.SUPPORTED_EXTENSIONS
        assert ".avi" in VideoFileCapture.SUPPORTED_EXTENSIONS
        assert ".mov" in VideoFileCapture.SUPPORTED_EXTENSIONS
    
    def test_is_supported_file(self):
        """Test checking if file is supported."""
        assert VideoFileCapture.is_supported_file("video.mp4")
        assert VideoFileCapture.is_supported_file("video.MP4")
        assert not VideoFileCapture.is_supported_file("video.txt")
    
    def test_open_nonexistent(self):
        """Test opening a non-existent file."""
        capture = VideoFileCapture("/nonexistent/video.mp4")
        assert not capture.open()


class TestImageFolderCapture:
    """Tests for ImageFolderCapture."""
    
    def test_supported_extensions(self):
        """Test supported image extensions."""
        assert ".jpg" in ImageFolderCapture.SUPPORTED_EXTENSIONS
        assert ".png" in ImageFolderCapture.SUPPORTED_EXTENSIONS
        assert ".jpeg" in ImageFolderCapture.SUPPORTED_EXTENSIONS
    
    def test_open_nonexistent(self):
        """Test opening a non-existent folder."""
        capture = ImageFolderCapture("/nonexistent/folder")
        assert not capture.open()
    
    def test_open_empty_folder(self, temp_dir):
        """Test opening an empty folder."""
        capture = ImageFolderCapture(temp_dir)
        assert not capture.open()  # Should fail - no images


class TestEnumerateWebcams:
    """Tests for webcam enumeration."""
    
    def test_enumerate_returns_list(self):
        """Test that enumerate_webcams returns a list."""
        # This may or may not find webcams depending on the system
        webcams = enumerate_webcams()
        assert isinstance(webcams, list)
        
        for webcam in webcams:
            assert isinstance(webcam, CaptureSourceInfo)
            assert webcam.source_type == CaptureSourceType.WEBCAM


class TestFrameToSave:
    """Tests for FrameToSave dataclass."""
    
    def test_create_frame_to_save(self):
        """Test creating a frame to save."""
        rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        
        frame = FrameToSave(
            frame_index=0,
            rgb=rgb,
            timestamp=1.5,
        )
        
        assert frame.frame_index == 0
        assert frame.rgb.shape == (480, 640, 3)
        assert frame.depth is None
        assert frame.timestamp == 1.5
    
    def test_frame_with_depth(self):
        """Test frame to save with depth."""
        rgb = np.zeros((480, 640, 3), dtype=np.uint8)
        depth = np.ones((480, 640), dtype=np.uint16) * 1000
        
        frame = FrameToSave(
            frame_index=5,
            rgb=rgb,
            depth=depth,
            timestamp=2.0,
        )
        
        assert frame.depth is not None
        assert frame.depth.shape == (480, 640)


class TestFrameSaver:
    """Tests for FrameSaver."""
    
    def test_create_saver(self, temp_dir):
        """Test creating a frame saver."""
        saver = FrameSaver(output_dir=temp_dir)
        
        assert saver.output_dir == Path(temp_dir)
        assert saver.rgb_format == "jpg"
        assert saver.depth_format == "png"
        assert not saver.is_running
    
    def test_start_stop(self, temp_dir):
        """Test starting and stopping the saver."""
        saver = FrameSaver(output_dir=temp_dir)
        
        saver.start()
        assert saver.is_running
        assert (temp_dir / "rgb").exists()
        assert (temp_dir / "depth").exists()
        
        saver.stop()
        assert not saver.is_running
    
    def test_save_rgb_frame(self, temp_dir):
        """Test saving an RGB frame."""
        saver = FrameSaver(output_dir=temp_dir)
        saver.start()
        
        # Create a test frame (red image)
        rgb = np.zeros((100, 100, 3), dtype=np.uint8)
        rgb[:, :, 0] = 255  # Red
        
        result = saver.save_frame(
            frame_index=0,
            rgb=rgb,
        )
        
        assert result is True
        
        saver.stop()
        
        # Check file was created
        assert saver.saved_count >= 1
        rgb_files = list((temp_dir / "rgb").glob("*.jpg"))
        assert len(rgb_files) == 1
        assert rgb_files[0].name == "frame_000000.jpg"
    
    def test_save_rgbd_frame(self, temp_dir):
        """Test saving an RGB+Depth frame."""
        saver = FrameSaver(output_dir=temp_dir)
        saver.start()
        
        rgb = np.zeros((100, 100, 3), dtype=np.uint8)
        rgb[:, :, 1] = 255  # Green
        depth = np.ones((100, 100), dtype=np.uint16) * 2000  # 2 meters
        
        saver.save_frame(frame_index=0, rgb=rgb, depth=depth)
        saver.stop()
        
        # Check both files were created
        rgb_files = list((temp_dir / "rgb").glob("*.jpg"))
        depth_files = list((temp_dir / "depth").glob("*.png"))
        
        assert len(rgb_files) == 1
        assert len(depth_files) == 1
    
    def test_save_multiple_frames(self, temp_dir):
        """Test saving multiple frames."""
        saver = FrameSaver(output_dir=temp_dir)
        saver.start()
        
        for i in range(5):
            rgb = np.random.randint(0, 255, (50, 50, 3), dtype=np.uint8)
            saver.save_frame(frame_index=i, rgb=rgb)
        
        saver.stop()
        
        assert saver.saved_count == 5
        assert saver.error_count == 0
        
        rgb_files = saver.get_frame_paths()
        assert len(rgb_files) == 5
    
    def test_get_paths(self, temp_dir):
        """Test getting saved frame paths."""
        saver = FrameSaver(output_dir=temp_dir)
        saver.start()
        
        for i in range(3):
            rgb = np.random.randint(0, 255, (50, 50, 3), dtype=np.uint8)
            depth = np.ones((50, 50), dtype=np.uint16) * 1000
            saver.save_frame(frame_index=i, rgb=rgb, depth=depth)
        
        saver.stop()
        
        rgb_paths = saver.get_frame_paths()
        depth_paths = saver.get_depth_paths()
        
        assert len(rgb_paths) == 3
        assert len(depth_paths) == 3
        
        # Check paths are sorted
        assert rgb_paths[0].name < rgb_paths[1].name < rgb_paths[2].name
    
    def test_not_running_returns_false(self, temp_dir):
        """Test that save_frame returns False when not running."""
        saver = FrameSaver(output_dir=temp_dir)
        
        rgb = np.zeros((50, 50, 3), dtype=np.uint8)
        result = saver.save_frame(frame_index=0, rgb=rgb)
        
        assert result is False

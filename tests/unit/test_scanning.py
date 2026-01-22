"""
Unit tests for core.scanning module.

Tests ScanState, ScanConfig, ScanStats, and PointCloudAccumulator.
"""

import pytest
import numpy as np
from datetime import datetime, timedelta
from uuid import uuid4

from core.scanning.types import ScanState, ScanConfig, ScanStats
from core.scanning.point_cloud import PointCloudAccumulator, PointCloudStats
from core.tracking.types import CameraPose, TrackedFrame, KeyframeData, TrackingStatus


class TestScanState:
    """Tests for ScanState enum."""
    
    def test_state_values(self):
        """Test all state values exist."""
        assert ScanState.IDLE.value == "idle"
        assert ScanState.INITIALIZING.value == "initializing"
        assert ScanState.SCANNING.value == "scanning"
        assert ScanState.PAUSED.value == "paused"
        assert ScanState.FINALIZING.value == "finalizing"
        assert ScanState.COMPLETED.value == "completed"
        assert ScanState.FAILED.value == "failed"
    
    def test_state_string_comparison(self):
        """Test string comparison works."""
        assert ScanState.SCANNING == "scanning"


class TestScanConfig:
    """Tests for ScanConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = ScanConfig()
        
        assert config.use_slam is True
        assert config.capture_rgb is True
        assert config.capture_depth is True
        assert config.voxel_size == 0.005
        assert config.max_points == 10_000_000
        assert config.depth_min == 0.1
        assert config.depth_max == 3.0
        assert config.min_keyframe_distance == 0.02
        assert config.keyframe_every_nth_frame == 4
    
    def test_custom_config(self):
        """Test custom configuration."""
        config = ScanConfig(
            use_slam=False,
            voxel_size=0.01,
            depth_max=5.0,
        )
        
        assert config.use_slam is False
        assert config.voxel_size == 0.01
        assert config.depth_max == 5.0
        # Defaults should still apply
        assert config.capture_rgb is True


class TestScanStats:
    """Tests for ScanStats dataclass."""
    
    def test_default_stats(self):
        """Test default statistics values."""
        stats = ScanStats()
        
        assert stats.start_time is None
        assert stats.total_frames == 0
        assert stats.keyframes == 0
        assert stats.duration_seconds == 0.0
        assert stats.frame_rate == 0.0
        assert stats.tracking_success_rate == 0.0
    
    def test_duration_calculation(self):
        """Test duration calculation."""
        start = datetime.now()
        end = start + timedelta(seconds=60)
        
        stats = ScanStats(
            start_time=start,
            end_time=end,
        )
        
        assert stats.duration_seconds == pytest.approx(60.0, rel=0.1)
    
    def test_frame_rate_calculation(self):
        """Test frame rate calculation."""
        start = datetime.now()
        end = start + timedelta(seconds=10)
        
        stats = ScanStats(
            start_time=start,
            end_time=end,
            total_frames=300,
        )
        
        assert stats.frame_rate == pytest.approx(30.0, rel=0.1)
    
    def test_tracking_success_rate(self):
        """Test tracking success rate."""
        stats = ScanStats(
            total_frames=100,
            tracked_frames=90,
        )
        
        assert stats.tracking_success_rate == pytest.approx(0.9)
    
    def test_scan_volume(self):
        """Test scan volume calculation."""
        stats = ScanStats(
            bounds_min=[0.0, 0.0, 0.0],
            bounds_max=[1.0, 2.0, 0.5],
        )
        
        # 1 * 2 * 0.5 = 1.0 cubic meters
        assert stats.scan_volume == pytest.approx(1.0)
    
    def test_to_dict(self):
        """Test serialization to dictionary."""
        start = datetime(2026, 1, 22, 12, 0, 0)
        end = datetime(2026, 1, 22, 12, 1, 0)
        
        stats = ScanStats(
            start_time=start,
            end_time=end,
            total_frames=1800,
            tracked_frames=1750,
            keyframes=60,
        )
        
        d = stats.to_dict()
        
        assert d["total_frames"] == 1800
        assert d["keyframes"] == 60
        assert d["duration_seconds"] == pytest.approx(60.0, rel=0.1)
        assert d["frame_rate"] == pytest.approx(30.0, rel=0.1)


class TestPointCloudStats:
    """Tests for PointCloudStats dataclass."""
    
    def test_default_stats(self):
        """Test default values."""
        stats = PointCloudStats()
        
        assert stats.total_points == 0
        assert stats.filtered_points == 0
        assert stats.keyframes_integrated == 0
        assert stats.bounds_size is None
    
    def test_bounds_size(self):
        """Test bounds size calculation."""
        stats = PointCloudStats(
            bounds_min=np.array([0.0, 0.0, 0.0], dtype=np.float32),
            bounds_max=np.array([1.0, 2.0, 3.0], dtype=np.float32),
        )
        
        size = stats.bounds_size
        assert size is not None
        assert size[0] == pytest.approx(1.0)
        assert size[1] == pytest.approx(2.0)
        assert size[2] == pytest.approx(3.0)


class TestPointCloudAccumulator:
    """Tests for PointCloudAccumulator class."""
    
    @pytest.fixture
    def accumulator(self):
        """Create accumulator for tests."""
        return PointCloudAccumulator(
            voxel_size=0.01,
            max_points=100000,
        )
    
    @pytest.fixture
    def sample_points(self):
        """Create sample points."""
        return np.random.randn(1000, 3).astype(np.float32) * 0.5
    
    @pytest.fixture
    def sample_colors(self):
        """Create sample colors."""
        return np.random.randint(0, 255, (1000, 3), dtype=np.uint8)
    
    @pytest.fixture
    def sample_pose(self):
        """Create sample camera pose at origin."""
        return CameraPose(
            timestamp=0.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
    
    @pytest.fixture
    def sample_keyframe(self, sample_pose):
        """Create sample keyframe with point cloud."""
        rgb = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=rgb,
            pose=sample_pose,
        )
        
        # Point cloud in camera coordinates (within depth range)
        points = np.random.randn(500, 3).astype(np.float32) * 0.3
        points[:, 2] += 1.0  # Move in front of camera
        
        colors = np.random.randint(0, 255, (500, 3), dtype=np.uint8)
        
        return KeyframeData(
            id=1,
            frame=frame,
            point_cloud=points,
            point_colors=colors,
        )
    
    def test_initial_state(self, accumulator):
        """Test accumulator starts empty."""
        assert accumulator.point_count == 0
        assert not accumulator.has_colors
        assert accumulator.stats.total_points == 0
    
    def test_add_points(self, accumulator, sample_points, sample_colors):
        """Test adding raw points."""
        count = accumulator.add_points(sample_points, sample_colors)
        
        assert count > 0
        assert accumulator.point_count > 0
        assert accumulator.has_colors
    
    def test_add_points_with_pose(self, accumulator, sample_points, sample_pose):
        """Test adding points with pose transformation."""
        # Move pose 1 meter forward
        sample_pose.position = np.array([0.0, 0.0, 1.0])
        
        count = accumulator.add_points(sample_points, pose=sample_pose)
        
        # Points should be transformed
        points, _ = accumulator.get_point_cloud()
        assert points is not None
        
        # Mean Z should be approximately 1.0 (from pose) + 0 (from random points)
        assert np.abs(points[:, 2].mean() - 1.0) < 1.0
    
    def test_add_keyframe(self, accumulator, sample_keyframe):
        """Test adding keyframe."""
        success = accumulator.add_keyframe(sample_keyframe)
        
        assert success
        assert accumulator.point_count > 0
        assert accumulator.stats.keyframes_integrated == 1
    
    def test_add_duplicate_keyframe(self, accumulator, sample_keyframe):
        """Test adding same keyframe twice is rejected."""
        accumulator.add_keyframe(sample_keyframe)
        success = accumulator.add_keyframe(sample_keyframe)
        
        assert not success
        assert accumulator.stats.keyframes_integrated == 1
    
    def test_get_point_cloud(self, accumulator, sample_points, sample_colors):
        """Test getting point cloud as numpy arrays."""
        accumulator.add_points(sample_points, sample_colors)
        
        points, colors = accumulator.get_point_cloud()
        
        assert points is not None
        assert points.dtype == np.float32
        assert points.shape[1] == 3
        
        assert colors is not None
        assert colors.dtype == np.uint8
        assert colors.shape[1] == 3
    
    def test_get_open3d_cloud(self, accumulator, sample_points):
        """Test getting Open3D point cloud."""
        accumulator.add_points(sample_points)
        
        cloud = accumulator.get_open3d_cloud()
        
        assert cloud is not None
        assert len(cloud.points) > 0
    
    def test_get_downsampled(self, accumulator, sample_points):
        """Test getting downsampled cloud."""
        accumulator.add_points(sample_points)
        
        original_count = accumulator.point_count
        downsampled = accumulator.get_downsampled(voxel_size=0.05)
        
        # Downsampled should have fewer or equal points
        assert len(downsampled.points) <= original_count
    
    def test_clear(self, accumulator, sample_points):
        """Test clearing accumulator."""
        accumulator.add_points(sample_points)
        assert accumulator.point_count > 0
        
        accumulator.clear()
        
        assert accumulator.point_count == 0
        assert accumulator.stats.total_points == 0
    
    def test_bounds_tracking(self, accumulator):
        """Test bounding box is tracked correctly."""
        # Add points at known locations
        points = np.array([
            [0.0, 0.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 2.0, 0.0],
            [0.0, 0.0, 3.0],
        ], dtype=np.float32)
        
        accumulator.add_points(points)
        
        stats = accumulator.stats
        assert stats.bounds_min is not None
        assert stats.bounds_max is not None
        
        np.testing.assert_array_almost_equal(stats.bounds_min, [0.0, 0.0, 0.0])
        np.testing.assert_array_almost_equal(stats.bounds_max, [1.0, 2.0, 3.0])
    
    def test_save_point_cloud(self, accumulator, sample_points, tmp_path):
        """Test saving point cloud to file."""
        accumulator.add_points(sample_points)
        
        output_path = str(tmp_path / "test_cloud.ply")
        success = accumulator.save(output_path)
        
        assert success
        assert (tmp_path / "test_cloud.ply").exists()


class TestScanSessionBasics:
    """Basic tests for ScanSession - no camera required."""
    
    def test_scan_state_transitions(self):
        """Test valid state transitions."""
        # These are logical checks, not full session tests
        valid_transitions = {
            ScanState.IDLE: [ScanState.INITIALIZING],
            ScanState.INITIALIZING: [ScanState.SCANNING, ScanState.FAILED],
            ScanState.SCANNING: [ScanState.PAUSED, ScanState.FINALIZING],
            ScanState.PAUSED: [ScanState.SCANNING, ScanState.FINALIZING],
            ScanState.FINALIZING: [ScanState.COMPLETED],
            ScanState.COMPLETED: [ScanState.IDLE],
            ScanState.FAILED: [ScanState.IDLE],
        }
        
        # Just verify the structure
        assert ScanState.IDLE in valid_transitions
        assert len(valid_transitions[ScanState.SCANNING]) == 2

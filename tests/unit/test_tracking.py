"""
Unit tests for core.tracking module.

Tests CameraPose, TrackedFrame, KeyframeData, and TrackingProvider.
"""

import pytest
import numpy as np
from numpy.testing import assert_array_almost_equal

from core.tracking.types import (
    CameraPose,
    TrackedFrame,
    KeyframeData,
    MapUpdate,
    TrackingStatus,
)
from core.tracking.base import TrackingProvider


class TestCameraPose:
    """Tests for CameraPose dataclass."""
    
    def test_identity_pose(self):
        """Test pose at origin with no rotation."""
        pose = CameraPose(
            timestamp=0.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),  # Identity quaternion
        )
        
        assert pose.timestamp == 0.0
        assert_array_almost_equal(pose.position, [0.0, 0.0, 0.0])
        assert_array_almost_equal(pose.orientation, [1.0, 0.0, 0.0, 0.0])
        assert pose.tracking_status == TrackingStatus.TRACKING
        assert pose.confidence == 1.0
    
    def test_to_matrix_identity(self):
        """Test identity pose converts to identity matrix."""
        pose = CameraPose(
            timestamp=0.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        
        matrix = pose.to_matrix()
        expected = np.eye(4)
        
        assert matrix.shape == (4, 4)
        assert_array_almost_equal(matrix, expected)
    
    def test_to_matrix_translation_only(self):
        """Test pose with only translation."""
        pose = CameraPose(
            timestamp=1.0,
            position=np.array([1.0, 2.0, 3.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        
        matrix = pose.to_matrix()
        
        # Check translation column
        assert_array_almost_equal(matrix[:3, 3], [1.0, 2.0, 3.0])
        # Check rotation is identity
        assert_array_almost_equal(matrix[:3, :3], np.eye(3))
    
    def test_to_matrix_rotation_90_z(self):
        """Test 90 degree rotation around Z axis."""
        # Quaternion for 90 degrees around Z: (cos(45°), 0, 0, sin(45°))
        angle = np.pi / 2
        w = np.cos(angle / 2)
        z = np.sin(angle / 2)
        
        pose = CameraPose(
            timestamp=0.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([w, 0.0, 0.0, z]),
        )
        
        matrix = pose.to_matrix()
        
        # 90 degree Z rotation should swap X and Y axes
        expected_rotation = np.array([
            [0.0, -1.0, 0.0],
            [1.0, 0.0, 0.0],
            [0.0, 0.0, 1.0],
        ])
        assert_array_almost_equal(matrix[:3, :3], expected_rotation, decimal=5)
    
    def test_to_inverse_matrix(self):
        """Test inverse matrix is correct."""
        pose = CameraPose(
            timestamp=0.0,
            position=np.array([1.0, 2.0, 3.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        
        T = pose.to_matrix()
        T_inv = pose.to_inverse_matrix()
        
        # T * T_inv should be identity
        result = T @ T_inv
        assert_array_almost_equal(result, np.eye(4))
    
    def test_from_matrix_roundtrip(self):
        """Test from_matrix and to_matrix are inverses."""
        original = CameraPose(
            timestamp=1.5,
            position=np.array([1.0, -2.0, 3.5]),
            orientation=np.array([0.707, 0.0, 0.707, 0.0]),  # 90° around Y
        )
        # Normalize quaternion
        original.orientation = original.orientation / np.linalg.norm(original.orientation)
        
        matrix = original.to_matrix()
        reconstructed = CameraPose.from_matrix(matrix, timestamp=1.5)
        
        assert_array_almost_equal(reconstructed.position, original.position)
        # Quaternion could be negated but still represent same rotation
        dot = np.dot(reconstructed.orientation, original.orientation)
        assert abs(abs(dot) - 1.0) < 1e-5
    
    def test_distance_to(self):
        """Test Euclidean distance calculation."""
        pose1 = CameraPose(
            timestamp=0.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        pose2 = CameraPose(
            timestamp=1.0,
            position=np.array([3.0, 4.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        
        distance = pose1.distance_to(pose2)
        assert distance == pytest.approx(5.0)  # 3-4-5 triangle
    
    def test_to_dict(self):
        """Test serialization to dictionary."""
        pose = CameraPose(
            timestamp=1.5,
            position=np.array([1.0, 2.0, 3.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
            velocity=np.array([0.1, 0.2, 0.3]),
            tracking_status=TrackingStatus.TRACKING,
            confidence=0.95,
        )
        
        d = pose.to_dict()
        
        assert d["timestamp"] == 1.5
        assert d["position"] == [1.0, 2.0, 3.0]
        assert d["orientation"] == [1.0, 0.0, 0.0, 0.0]
        assert d["velocity"] == [0.1, 0.2, 0.3]
        assert d["tracking_status"] == "tracking"
        assert d["confidence"] == 0.95


class TestTrackedFrame:
    """Tests for TrackedFrame dataclass."""
    
    @pytest.fixture
    def sample_rgb(self):
        """Create sample RGB image."""
        return np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
    
    @pytest.fixture
    def sample_depth(self):
        """Create sample depth image."""
        return np.random.uniform(0.5, 5.0, (480, 640)).astype(np.float32)
    
    @pytest.fixture
    def sample_pose(self):
        """Create sample camera pose."""
        return CameraPose(
            timestamp=1.0,
            position=np.array([1.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
    
    def test_basic_frame(self, sample_rgb):
        """Test creating basic frame without depth or pose."""
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=sample_rgb,
        )
        
        assert frame.frame_index == 0
        assert frame.timestamp == 0.0
        assert frame.rgb.shape == (480, 640, 3)
        assert not frame.has_depth
        assert not frame.has_pose
    
    def test_frame_with_depth(self, sample_rgb, sample_depth):
        """Test frame with depth data."""
        frame = TrackedFrame(
            frame_index=1,
            timestamp=0.033,
            rgb=sample_rgb,
            depth=sample_depth,
        )
        
        assert frame.has_depth
        assert frame.depth.shape == (480, 640)
    
    def test_frame_with_pose(self, sample_rgb, sample_pose):
        """Test frame with valid pose."""
        frame = TrackedFrame(
            frame_index=2,
            timestamp=0.066,
            rgb=sample_rgb,
            pose=sample_pose,
        )
        
        assert frame.has_pose
        assert frame.pose.timestamp == 1.0
    
    def test_frame_with_lost_pose(self, sample_rgb):
        """Test frame with lost tracking has_pose is False."""
        lost_pose = CameraPose(
            timestamp=1.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
            tracking_status=TrackingStatus.LOST,
        )
        
        frame = TrackedFrame(
            frame_index=3,
            timestamp=0.1,
            rgb=sample_rgb,
            pose=lost_pose,
        )
        
        # has_pose should be False when tracking is lost
        assert not frame.has_pose
        assert frame.pose is not None  # pose exists but isn't valid
    
    def test_width_height(self, sample_rgb):
        """Test width and height properties."""
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=sample_rgb,
        )
        
        assert frame.width == 640
        assert frame.height == 480
    
    def test_compute_sharpness(self, sample_rgb):
        """Test sharpness computation."""
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=sample_rgb,
        )
        
        sharpness = frame.compute_sharpness()
        
        assert frame.sharpness == sharpness
        assert sharpness >= 0  # Variance is non-negative
    
    def test_compute_brightness(self, sample_rgb):
        """Test brightness computation."""
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=sample_rgb,
        )
        
        brightness = frame.compute_brightness()
        
        assert frame.brightness == brightness
        assert 0 <= brightness <= 255


class TestKeyframeData:
    """Tests for KeyframeData dataclass."""
    
    @pytest.fixture
    def sample_frame(self):
        """Create sample tracked frame."""
        rgb = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        pose = CameraPose(
            timestamp=1.0,
            position=np.array([1.0, 2.0, 3.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        return TrackedFrame(
            frame_index=0,
            timestamp=1.0,
            rgb=rgb,
            pose=pose,
        )
    
    def test_basic_keyframe(self, sample_frame):
        """Test creating basic keyframe."""
        kf = KeyframeData(
            id=0,
            frame=sample_frame,
        )
        
        assert kf.id == 0
        assert kf.frame is sample_frame
        assert not kf.has_point_cloud
        assert kf.point_count == 0
        assert kf.feature_count == 0
    
    def test_keyframe_with_point_cloud(self, sample_frame):
        """Test keyframe with point cloud data."""
        points = np.random.randn(1000, 3).astype(np.float32)
        colors = np.random.randint(0, 255, (1000, 3), dtype=np.uint8)
        
        kf = KeyframeData(
            id=1,
            frame=sample_frame,
            point_cloud=points,
            point_colors=colors,
        )
        
        assert kf.has_point_cloud
        assert kf.point_count == 1000
    
    def test_get_world_point_cloud(self, sample_frame):
        """Test transforming point cloud to world coordinates."""
        # Camera-space points
        points = np.array([
            [0.0, 0.0, 1.0],  # Point 1m in front
            [1.0, 0.0, 1.0],  # Point 1m right, 1m in front
        ], dtype=np.float32)
        
        kf = KeyframeData(
            id=0,
            frame=sample_frame,
            point_cloud=points,
        )
        
        world_points = kf.get_world_point_cloud()
        
        assert world_points is not None
        assert world_points.shape == (2, 3)
        
        # Camera is at (1, 2, 3) with identity rotation
        # So world points should be camera position + local points
        expected = np.array([
            [1.0, 2.0, 4.0],  # (1,2,3) + (0,0,1)
            [2.0, 2.0, 4.0],  # (1,2,3) + (1,0,1)
        ])
        assert_array_almost_equal(world_points, expected, decimal=5)
    
    def test_get_world_point_cloud_no_pose(self):
        """Test world point cloud returns None without pose."""
        rgb = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=rgb,
            pose=None,
        )
        
        points = np.random.randn(100, 3).astype(np.float32)
        kf = KeyframeData(
            id=0,
            frame=frame,
            point_cloud=points,
        )
        
        assert kf.get_world_point_cloud() is None


class TestMapUpdate:
    """Tests for MapUpdate dataclass."""
    
    def test_empty_update(self):
        """Test empty map update."""
        update = MapUpdate()
        
        assert update.keyframe_ids == []
        assert update.map_point_ids == []
        assert not update.is_final
        assert not update.loop_closure_detected
        assert not update.has_updates
    
    def test_update_with_keyframes(self):
        """Test update with keyframe IDs."""
        update = MapUpdate(
            keyframe_ids=[1, 2, 3],
            map_point_ids=[10, 20],
        )
        
        assert update.has_updates
        assert len(update.keyframe_ids) == 3
        assert len(update.map_point_ids) == 2
    
    def test_final_update(self):
        """Test final map update."""
        update = MapUpdate(
            keyframe_ids=[5],
            is_final=True,
        )
        
        assert update.is_final
        assert update.has_updates
    
    def test_loop_closure(self):
        """Test loop closure detection."""
        update = MapUpdate(
            keyframe_ids=[10],
            loop_closure_detected=True,
        )
        
        assert update.loop_closure_detected


class TestTrackingStatus:
    """Tests for TrackingStatus enum."""
    
    def test_status_values(self):
        """Test all status values exist."""
        assert TrackingStatus.INITIALIZING.value == "initializing"
        assert TrackingStatus.TRACKING.value == "tracking"
        assert TrackingStatus.LOST.value == "lost"
        assert TrackingStatus.NOT_STARTED.value == "not_started"
    
    def test_status_string_comparison(self):
        """Test string comparison works."""
        status = TrackingStatus.TRACKING
        assert status == "tracking"


class TestTrackingProviderABC:
    """Tests for TrackingProvider abstract base class."""
    
    def test_cannot_instantiate_abc(self):
        """Test that abstract base class cannot be instantiated."""
        with pytest.raises(TypeError):
            TrackingProvider()
    
    def test_concrete_implementation(self):
        """Test creating a concrete implementation."""
        class MockTrackingProvider(TrackingProvider):
            def start(self, device_id=None):
                return True
            
            def stop(self):
                pass
            
            def get_pose(self):
                return None
            
            def get_frame(self):
                return None
            
            @property
            def is_running(self):
                return False
            
            @property
            def has_slam(self):
                return False
            
            @property
            def has_depth(self):
                return True
        
        provider = MockTrackingProvider()
        
        assert provider.status == TrackingStatus.NOT_STARTED
        assert not provider.is_tracking
        assert not provider.is_lost
        assert provider.has_depth
        assert not provider.has_slam
    
    def test_callbacks(self):
        """Test callback registration and emission."""
        class MockTrackingProvider(TrackingProvider):
            def start(self, device_id=None):
                return True
            
            def stop(self):
                pass
            
            def get_pose(self):
                return None
            
            def get_frame(self):
                return None
            
            @property
            def is_running(self):
                return False
            
            @property
            def has_slam(self):
                return False
            
            @property
            def has_depth(self):
                return True
            
            def emit_test_pose(self, pose):
                self._emit_pose(pose)
        
        provider = MockTrackingProvider()
        
        received_poses = []
        provider.set_pose_callback(lambda p: received_poses.append(p))
        
        test_pose = CameraPose(
            timestamp=1.0,
            position=np.array([0.0, 0.0, 0.0]),
            orientation=np.array([1.0, 0.0, 0.0, 0.0]),
        )
        
        provider.emit_test_pose(test_pose)
        
        assert len(received_poses) == 1
        assert received_poses[0] is test_pose
    
    def test_status_management(self):
        """Test status changes."""
        class MockTrackingProvider(TrackingProvider):
            def start(self, device_id=None):
                self._set_status(TrackingStatus.TRACKING)
                return True
            
            def stop(self):
                self._set_status(TrackingStatus.NOT_STARTED)
            
            def get_pose(self):
                return None
            
            def get_frame(self):
                return None
            
            @property
            def is_running(self):
                return self._status == TrackingStatus.TRACKING
            
            @property
            def has_slam(self):
                return False
            
            @property
            def has_depth(self):
                return True
            
            def lose_tracking(self):
                self._set_status(TrackingStatus.LOST)
        
        provider = MockTrackingProvider()
        
        assert provider.status == TrackingStatus.NOT_STARTED
        
        provider.start()
        assert provider.status == TrackingStatus.TRACKING
        assert provider.is_tracking
        
        provider.lose_tracking()
        assert provider.status == TrackingStatus.LOST
        assert provider.is_lost
        
        provider.stop()
        assert provider.status == TrackingStatus.NOT_STARTED

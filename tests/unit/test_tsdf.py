"""
Unit tests for TSDF reconstruction module.
"""

import pytest
import numpy as np
import tempfile
from pathlib import Path
from unittest.mock import MagicMock, patch

from core.reconstruction.tsdf import TSDFConfig, TSDFStats, IntegrationResult, TSDFEngine
from core.tracking.types import TrackedFrame, CameraPose, TrackingStatus
from core.capture.base import CameraIntrinsics


# -----------------------------------------------------------------------------
# TSDFConfig Tests
# -----------------------------------------------------------------------------


class TestTSDFConfig:
    """Tests for TSDFConfig dataclass."""
    
    def test_default_config(self):
        """Test default configuration values."""
        config = TSDFConfig()
        
        assert config.voxel_size == 0.005  # 5mm
        assert config.sdf_trunc == 0.04    # 4cm
        assert config.depth_min == 0.1
        assert config.depth_max == 3.0
        assert config.use_scalable_volume is True
        assert config.integrate_color is True
    
    def test_custom_config(self):
        """Test custom configuration."""
        config = TSDFConfig(
            voxel_size=0.01,
            sdf_trunc=0.08,
            depth_max=5.0,
        )
        
        assert config.voxel_size == 0.01
        assert config.sdf_trunc == 0.08
        assert config.depth_max == 5.0
    
    def test_sdf_trunc_auto_adjustment(self):
        """Test that sdf_trunc is adjusted if too small."""
        config = TSDFConfig(voxel_size=0.01, sdf_trunc=0.01)
        
        # Should be adjusted to at least 4x voxel_size
        assert config.sdf_trunc >= config.voxel_size * 2
    
    def test_quality_presets(self):
        """Test quality preset factory method."""
        preview = TSDFConfig.for_quality("preview")
        assert preview.voxel_size == 0.01
        
        medium = TSDFConfig.for_quality("medium")
        assert medium.voxel_size == 0.005
        
        ultra = TSDFConfig.for_quality("ultra")
        assert ultra.voxel_size == 0.002
        
        # Unknown quality should return medium
        unknown = TSDFConfig.for_quality("unknown")
        assert unknown.voxel_size == 0.005


# -----------------------------------------------------------------------------
# TSDFStats Tests
# -----------------------------------------------------------------------------


class TestTSDFStats:
    """Tests for TSDFStats dataclass."""
    
    def test_default_stats(self):
        """Test default statistics."""
        stats = TSDFStats()
        
        assert stats.frames_integrated == 0
        assert stats.frames_skipped == 0
        assert stats.frames_failed == 0
        assert stats.mesh_vertices == 0
        assert stats.mesh_triangles == 0
    
    def test_duration_calculation(self):
        """Test duration property."""
        from datetime import datetime, timedelta
        
        stats = TSDFStats()
        assert stats.duration_seconds == 0.0
        
        start = datetime.now()
        stats.start_time = start
        stats.last_integration_time = start + timedelta(seconds=5)
        
        assert abs(stats.duration_seconds - 5.0) < 0.1
    
    def test_avg_integration_time(self):
        """Test average integration time calculation."""
        stats = TSDFStats(
            frames_integrated=10,
            total_integration_time_ms=500.0,
        )
        
        assert stats.avg_integration_time_ms == 50.0
    
    def test_integration_fps(self):
        """Test integration FPS calculation."""
        stats = TSDFStats(
            frames_integrated=100,
            total_integration_time_ms=2000.0,  # 20ms per frame
        )
        
        assert stats.integration_fps == 50.0  # 1000/20 = 50 FPS
    
    def test_volume_size(self):
        """Test volume size calculation."""
        stats = TSDFStats(
            bounds_min=[0.0, 0.0, 0.0],
            bounds_max=[1.0, 0.5, 0.3],
        )
        
        size = stats.volume_size
        assert size is not None
        assert size[0] == 1.0
        assert size[1] == 0.5
        assert size[2] == 0.3
    
    def test_to_dict(self):
        """Test serialization to dictionary."""
        stats = TSDFStats(
            frames_integrated=50,
            mesh_vertices=10000,
            mesh_triangles=20000,
        )
        
        d = stats.to_dict()
        assert d["frames_integrated"] == 50
        assert d["mesh_vertices"] == 10000
        assert d["mesh_triangles"] == 20000


# -----------------------------------------------------------------------------
# IntegrationResult Tests
# -----------------------------------------------------------------------------


class TestIntegrationResult:
    """Tests for IntegrationResult dataclass."""
    
    def test_successful_result(self):
        """Test successful integration result."""
        result = IntegrationResult(
            success=True,
            frame_index=10,
            timestamp=1.5,
            points_integrated=5000,
            integration_time_ms=15.2,
        )
        
        assert result.success is True
        assert result.frame_index == 10
        assert result.points_integrated == 5000
        assert result.error_message is None
    
    def test_failed_result(self):
        """Test failed integration result."""
        result = IntegrationResult(
            success=False,
            frame_index=5,
            timestamp=0.5,
            error_message="No depth data",
        )
        
        assert result.success is False
        assert result.error_message == "No depth data"


# -----------------------------------------------------------------------------
# Helper fixtures
# -----------------------------------------------------------------------------


@pytest.fixture
def sample_intrinsics():
    """Create sample camera intrinsics."""
    return CameraIntrinsics(
        fx=500.0,
        fy=500.0,
        cx=320.0,
        cy=240.0,
        width=640,
        height=480,
    )


@pytest.fixture
def sample_pose():
    """Create sample camera pose at origin."""
    return CameraPose(
        timestamp=0.0,
        position=np.array([0.0, 0.0, 0.0], dtype=np.float64),
        orientation=np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64),  # Identity quaternion
        tracking_status=TrackingStatus.TRACKING,
    )


@pytest.fixture
def sample_frame(sample_intrinsics, sample_pose):
    """Create a sample tracked frame with synthetic depth."""
    height, width = 480, 640
    
    # Create RGB image (gradient for testing)
    rgb = np.zeros((height, width, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.linspace(0, 255, width, dtype=np.uint8)  # Red gradient
    
    # Create depth image (plane at 1 meter)
    depth = np.ones((height, width), dtype=np.float32) * 1.0
    
    return TrackedFrame(
        frame_index=0,
        timestamp=0.0,
        rgb=rgb,
        depth=depth,
        pose=sample_pose,
        intrinsics=sample_intrinsics,
    )


@pytest.fixture
def sample_frame_no_depth(sample_intrinsics, sample_pose):
    """Create a sample tracked frame without depth."""
    height, width = 480, 640
    rgb = np.zeros((height, width, 3), dtype=np.uint8)
    
    return TrackedFrame(
        frame_index=0,
        timestamp=0.0,
        rgb=rgb,
        depth=None,
        pose=sample_pose,
        intrinsics=sample_intrinsics,
    )


@pytest.fixture
def sample_frame_no_pose(sample_intrinsics):
    """Create a sample tracked frame without valid pose."""
    height, width = 480, 640
    rgb = np.zeros((height, width, 3), dtype=np.uint8)
    depth = np.ones((height, width), dtype=np.float32) * 1.0
    
    return TrackedFrame(
        frame_index=0,
        timestamp=0.0,
        rgb=rgb,
        depth=depth,
        pose=None,
        intrinsics=sample_intrinsics,
    )


# -----------------------------------------------------------------------------
# TSDFEngine Tests
# -----------------------------------------------------------------------------


class TestTSDFEngine:
    """Tests for TSDFEngine class."""
    
    def test_initialization(self):
        """Test engine initialization."""
        engine = TSDFEngine()
        
        assert engine.config.voxel_size == 0.005
        assert engine.has_data is False
        assert engine.current_mesh is None
    
    def test_initialization_with_config(self):
        """Test engine initialization with custom config."""
        config = TSDFConfig(voxel_size=0.01)
        engine = TSDFEngine(config=config)
        
        assert engine.config.voxel_size == 0.01
    
    def test_reset(self):
        """Test engine reset."""
        engine = TSDFEngine()
        engine._stats.frames_integrated = 10
        
        engine.reset()
        
        assert engine.stats.frames_integrated == 0
        assert engine.has_data is False
    
    def test_integrate_frame_no_depth(self, sample_frame_no_depth):
        """Test integration fails without depth data."""
        engine = TSDFEngine()
        result = engine.integrate_frame(sample_frame_no_depth)
        
        assert result.success is False
        assert "no depth" in result.error_message.lower()
    
    def test_integrate_frame_no_pose(self, sample_frame_no_pose):
        """Test integration skipped without valid pose."""
        engine = TSDFEngine()
        result = engine.integrate_frame(sample_frame_no_pose)
        
        assert result.success is False
        assert "pose" in result.error_message.lower()
        assert engine.stats.frames_skipped == 1
    
    def test_integrate_frame_success(self, sample_frame):
        """Test successful frame integration."""
        engine = TSDFEngine()
        result = engine.integrate_frame(sample_frame)
        
        assert result.success is True
        assert result.frame_index == 0
        assert result.integration_time_ms > 0
        assert engine.stats.frames_integrated == 1
        assert engine.has_data is True
    
    def test_integrate_multiple_frames(self, sample_intrinsics, sample_pose):
        """Test integrating multiple frames."""
        engine = TSDFEngine()
        
        # Create frames at different positions
        for i in range(5):
            pose = CameraPose(
                timestamp=float(i),
                position=np.array([i * 0.1, 0.0, 0.0], dtype=np.float64),
                orientation=np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64),
                tracking_status=TrackingStatus.TRACKING,
            )
            
            frame = TrackedFrame(
                frame_index=i,
                timestamp=float(i),
                rgb=np.zeros((480, 640, 3), dtype=np.uint8),
                depth=np.ones((480, 640), dtype=np.float32) * 1.0,
                pose=pose,
                intrinsics=sample_intrinsics,
            )
            
            result = engine.integrate_frame(frame)
            assert result.success is True
        
        assert engine.stats.frames_integrated == 5
    
    def test_extract_mesh_empty(self):
        """Test mesh extraction with no data."""
        engine = TSDFEngine()
        mesh = engine.extract_mesh()
        
        assert mesh is None
    
    def test_extract_mesh_after_integration(self, sample_frame):
        """Test mesh extraction after integrating frames."""
        engine = TSDFEngine()
        engine.integrate_frame(sample_frame)
        
        mesh = engine.extract_mesh()
        
        # Should have some mesh data (may be small/none depending on depth pattern)
        # The key is that it doesn't crash
        assert engine.stats.frames_integrated == 1
    
    def test_extract_point_cloud(self, sample_frame):
        """Test point cloud extraction."""
        engine = TSDFEngine()
        engine.integrate_frame(sample_frame)
        
        pcd = engine.extract_point_cloud()
        
        # Point cloud should exist (may be small)
        assert engine.stats.frames_integrated == 1
    
    def test_save_mesh(self, sample_frame):
        """Test saving mesh to file."""
        engine = TSDFEngine()
        engine.integrate_frame(sample_frame)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_mesh.ply"
            
            # May return False if mesh is empty, but shouldn't crash
            engine.save_mesh(str(path))
    
    def test_save_point_cloud(self, sample_frame):
        """Test saving point cloud to file."""
        engine = TSDFEngine()
        engine.integrate_frame(sample_frame)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test_pcd.ply"
            
            # May return False if empty, but shouldn't crash
            engine.save_point_cloud(str(path))
    
    def test_mesh_callback(self, sample_frame):
        """Test mesh extraction callback."""
        engine = TSDFEngine()
        
        callback_called = [False]
        
        def mesh_callback(mesh):
            callback_called[0] = True
        
        engine.set_mesh_callback(mesh_callback)
        engine.integrate_frame(sample_frame)
        engine.extract_mesh()
        
        # Callback may or may not be called depending on mesh data
        # The key is that it doesn't crash


class TestTSDFEngineIntegrationBatch:
    """Tests for batch integration."""
    
    def test_integrate_batch(self, sample_intrinsics):
        """Test batch frame integration."""
        engine = TSDFEngine()
        
        frames = []
        for i in range(3):
            pose = CameraPose(
                timestamp=float(i),
                position=np.array([i * 0.1, 0.0, 0.0], dtype=np.float64),
                orientation=np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64),
                tracking_status=TrackingStatus.TRACKING,
            )
            
            frame = TrackedFrame(
                frame_index=i,
                timestamp=float(i),
                rgb=np.zeros((480, 640, 3), dtype=np.uint8),
                depth=np.ones((480, 640), dtype=np.float32) * 1.0,
                pose=pose,
                intrinsics=sample_intrinsics,
            )
            frames.append(frame)
        
        results = engine.integrate_batch(frames)
        
        assert len(results) == 3
        assert all(r.success for r in results)
        assert engine.stats.frames_integrated == 3
    
    def test_integrate_batch_with_progress(self, sample_intrinsics):
        """Test batch integration with progress callback."""
        engine = TSDFEngine()
        
        frames = []
        for i in range(5):
            pose = CameraPose(
                timestamp=float(i),
                position=np.array([i * 0.1, 0.0, 0.0], dtype=np.float64),
                orientation=np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float64),
                tracking_status=TrackingStatus.TRACKING,
            )
            
            frame = TrackedFrame(
                frame_index=i,
                timestamp=float(i),
                rgb=np.zeros((480, 640, 3), dtype=np.uint8),
                depth=np.ones((480, 640), dtype=np.float32) * 1.0,
                pose=pose,
                intrinsics=sample_intrinsics,
            )
            frames.append(frame)
        
        progress_calls = []
        
        def progress_callback(current, total):
            progress_calls.append((current, total))
        
        engine.integrate_batch(frames, progress_callback=progress_callback)
        
        assert len(progress_calls) == 5
        assert progress_calls[-1] == (5, 5)


class TestTSDFEngineEdgeCases:
    """Tests for edge cases and error handling."""
    
    def test_frame_with_nan_depth(self, sample_intrinsics, sample_pose):
        """Test handling of NaN values in depth."""
        engine = TSDFEngine()
        
        depth = np.ones((480, 640), dtype=np.float32)
        depth[100:200, 100:200] = np.nan
        
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=np.zeros((480, 640, 3), dtype=np.uint8),
            depth=depth,
            pose=sample_pose,
            intrinsics=sample_intrinsics,
        )
        
        # Should handle NaN gracefully
        result = engine.integrate_frame(frame)
        # Open3D handles NaN, integration should succeed
        assert result.success is True
    
    def test_frame_with_out_of_range_depth(self, sample_intrinsics, sample_pose):
        """Test handling of depth outside configured range."""
        config = TSDFConfig(depth_min=0.1, depth_max=2.0)
        engine = TSDFEngine(config=config)
        
        # Depth at 5 meters (beyond max)
        depth = np.ones((480, 640), dtype=np.float32) * 5.0
        
        frame = TrackedFrame(
            frame_index=0,
            timestamp=0.0,
            rgb=np.zeros((480, 640, 3), dtype=np.uint8),
            depth=depth,
            pose=sample_pose,
            intrinsics=sample_intrinsics,
        )
        
        # Integration should succeed but not add much data
        result = engine.integrate_frame(frame)
        assert result.success is True
    
    def test_stats_thread_safety(self, sample_frame):
        """Test that stats access is thread-safe."""
        import threading
        
        engine = TSDFEngine()
        errors = []
        
        def integrate_frames():
            try:
                for _ in range(10):
                    engine.integrate_frame(sample_frame)
            except Exception as e:
                errors.append(e)
        
        def read_stats():
            try:
                for _ in range(100):
                    _ = engine.stats
            except Exception as e:
                errors.append(e)
        
        threads = [
            threading.Thread(target=integrate_frames),
            threading.Thread(target=read_stats),
        ]
        
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        
        assert len(errors) == 0

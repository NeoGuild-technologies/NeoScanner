"""
Tests for Pydantic models.
"""

import pytest
from datetime import datetime
from uuid import UUID, uuid4
from pathlib import Path

from models import (
    Project,
    ProjectStatus,
    ProjectSettings,
    Session,
    SessionStatus,
    CaptureMetadata,
    KeyframeInfo,
    ReconstructionResult,
    ReconstructionConfig,
    QualityPreset,
)
from core.capture.base import CaptureSourceType


class TestProject:
    """Tests for Project model."""
    
    def test_create_project(self):
        """Test creating a basic project."""
        project = Project(name="Test Project")
        
        assert project.name == "Test Project"
        assert project.description == ""
        assert project.status == ProjectStatus.CREATED
        assert isinstance(project.id, UUID)
        assert isinstance(project.created_at, datetime)
    
    def test_project_with_all_fields(self):
        """Test creating a project with all fields."""
        project = Project(
            name="Full Project",
            description="A complete test project",
            status=ProjectStatus.IN_PROGRESS,
            tags=["test", "complete"],
        )
        
        assert project.name == "Full Project"
        assert project.description == "A complete test project"
        assert project.status == ProjectStatus.IN_PROGRESS
        assert project.tags == ["test", "complete"]
    
    def test_project_add_session(self):
        """Test adding a session to a project."""
        project = Project(name="Test")
        session_id = uuid4()
        
        assert project.session_count == 0
        project.add_session(session_id)
        assert project.session_count == 1
        assert session_id in project.session_ids
    
    def test_project_remove_session(self):
        """Test removing a session from a project."""
        project = Project(name="Test")
        session_id = uuid4()
        
        project.add_session(session_id)
        assert project.session_count == 1
        
        project.remove_session(session_id)
        assert project.session_count == 0
    
    def test_project_serialization(self):
        """Test project can be serialized to JSON."""
        project = Project(
            name="Serialization Test",
            tags=["json", "test"],
        )
        
        json_str = project.model_dump_json()
        assert "Serialization Test" in json_str
        assert "json" in json_str
    
    def test_project_deserialization(self):
        """Test project can be deserialized from dict."""
        data = {
            "name": "Deserialized Project",
            "description": "From dict",
            "status": "in_progress",
        }
        
        project = Project(**data)
        assert project.name == "Deserialized Project"
        assert project.status == ProjectStatus.IN_PROGRESS


class TestSession:
    """Tests for Session model."""
    
    def test_create_session(self):
        """Test creating a basic session."""
        project_id = uuid4()
        session = Session(project_id=project_id, name="Test Session")
        
        assert session.name == "Test Session"
        assert session.project_id == project_id
        assert session.status == SessionStatus.CAPTURING
        assert isinstance(session.id, UUID)
    
    def test_session_keyframes(self):
        """Test session keyframe management."""
        session = Session(project_id=uuid4(), name="Test")
        
        assert session.keyframe_count == 0
        
        keyframe = KeyframeInfo(
            frame_index=0,
            timestamp=1.0,
            rgb_path=Path("/tmp/frame_0.jpg"),
            sharpness_score=0.95,
        )
        session.add_keyframe(keyframe)
        
        assert session.keyframe_count == 1
    
    def test_session_reconstruction(self):
        """Test session reconstruction tracking."""
        session = Session(project_id=uuid4(), name="Test")
        
        assert session.latest_reconstruction is None
        assert not session.has_successful_reconstruction
        
        result = ReconstructionResult(
            engine="photogrammetry",
            started_at=datetime.now(),
            success=True,
        )
        session.add_reconstruction(result)
        
        assert session.latest_reconstruction is not None
        assert session.has_successful_reconstruction
        assert session.status == SessionStatus.RECONSTRUCTED


class TestCaptureMetadata:
    """Tests for CaptureMetadata model."""
    
    def test_create_capture_metadata(self):
        """Test creating capture metadata."""
        metadata = CaptureMetadata(
            source_type=CaptureSourceType.WEBCAM,
            source_name="Webcam 0",
            rgb_resolution=(1920, 1080),
            fps=30.0,
            intrinsics_fx=1400.0,
            intrinsics_fy=1400.0,
            intrinsics_cx=960.0,
            intrinsics_cy=540.0,
        )
        
        assert metadata.source_type == CaptureSourceType.WEBCAM
        assert metadata.rgb_resolution == (1920, 1080)
        assert metadata.fps == 30.0


class TestReconstructionConfig:
    """Tests for ReconstructionConfig model."""
    
    def test_default_config(self):
        """Test default reconstruction config."""
        config = ReconstructionConfig()
        
        assert config.quality == QualityPreset.MEDIUM
    
    def test_quality_presets(self):
        """Test different quality presets."""
        for preset in QualityPreset:
            config = ReconstructionConfig(quality=preset)
            assert config.quality == preset


class TestProjectSettings:
    """Tests for ProjectSettings model."""
    
    def test_default_settings(self):
        """Test default project settings."""
        settings = ProjectSettings()
        
        assert settings.default_rgb_resolution == (1920, 1080)
        assert settings.default_fps == 30
        assert settings.auto_keyframe_selection is True
        assert settings.default_export_format == "glb"

"""
Project model - Top-level container for scanning projects.
"""

from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Optional, List
from uuid import UUID, uuid4

from pydantic import BaseModel, Field


class ProjectStatus(str, Enum):
    """Project status."""
    CREATED = "created"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class Project(BaseModel):
    """
    A NeoScanner project.
    
    Projects are the top-level container that holds one or more scanning sessions.
    Each project has a name, description, and folder on disk.
    """
    id: UUID = Field(default_factory=uuid4)
    name: str
    description: str = ""
    status: ProjectStatus = ProjectStatus.CREATED
    
    # Timestamps
    created_at: datetime = Field(default_factory=datetime.now)
    modified_at: datetime = Field(default_factory=datetime.now)
    
    # Filesystem
    project_path: Optional[Path] = None
    
    # Session references (UUIDs)
    session_ids: List[UUID] = Field(default_factory=list)
    
    # Metadata
    tags: List[str] = Field(default_factory=list)
    thumbnail_path: Optional[Path] = None
    
    class Config:
        json_encoders = {
            datetime: lambda v: v.isoformat(),
            Path: str,
            UUID: str,
        }
    
    @property
    def session_count(self) -> int:
        """Number of sessions in this project."""
        return len(self.session_ids)
    
    def add_session(self, session_id: UUID) -> None:
        """Add a session to this project."""
        if session_id not in self.session_ids:
            self.session_ids.append(session_id)
            self.modified_at = datetime.now()
    
    def remove_session(self, session_id: UUID) -> None:
        """Remove a session from this project."""
        if session_id in self.session_ids:
            self.session_ids.remove(session_id)
            self.modified_at = datetime.now()
    
    def touch(self) -> None:
        """Update modified timestamp."""
        self.modified_at = datetime.now()


class ProjectSettings(BaseModel):
    """Per-project settings."""
    # Default capture settings for new sessions
    default_rgb_resolution: tuple[int, int] = (1920, 1080)
    default_fps: int = 30
    auto_keyframe_selection: bool = True
    
    # Reconstruction defaults
    reconstruction_quality: str = "medium"  # low, medium, high, ultra
    mesh_simplification_target: int = 100000  # target face count
    
    # Export defaults
    default_export_format: str = "glb"
    embed_textures: bool = True

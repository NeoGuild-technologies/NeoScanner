"""
Project and session storage.

Handles persistence of projects and sessions to disk.
"""

import json
import shutil
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Dict
from uuid import UUID
from loguru import logger

from models.project import Project, ProjectStatus, ProjectSettings
from models.session import Session, SessionStatus


class ProjectStore:
    """
    Manages project storage on disk.
    
    Directory structure:
    {projects_root}/
        {project_id}/
            project.json
            settings.json
            thumbnail.png
            sessions/
                {session_id}/
                    session.json
                    raw/
                        frame_0000.jpg
                        ...
                    keyframes/
                        kf_0000.jpg
                        ...
                    output/
                        pointcloud.ply
                        mesh.ply
                        model.glb
    """
    
    def __init__(self, projects_root: Path):
        """
        Initialize project store.
        
        Args:
            projects_root: Root directory for all projects
        """
        self.projects_root = Path(projects_root)
        self.projects_root.mkdir(parents=True, exist_ok=True)
        self._projects_cache: Dict[UUID, Project] = {}
    
    # -------------------------------------------------------------------------
    # Project operations
    # -------------------------------------------------------------------------
    
    def create_project(
        self,
        name: str,
        description: str = "",
        settings: Optional[ProjectSettings] = None,
    ) -> Project:
        """Create a new project."""
        project = Project(
            name=name,
            description=description,
        )
        
        # Create project directory
        project_dir = self.projects_root / str(project.id)
        project_dir.mkdir(parents=True, exist_ok=True)
        (project_dir / "sessions").mkdir(exist_ok=True)
        
        project.project_path = project_dir
        
        # Save project and settings
        self._save_project_json(project)
        if settings:
            self._save_settings_json(project.id, settings)
        else:
            self._save_settings_json(project.id, ProjectSettings())
        
        self._projects_cache[project.id] = project
        logger.info(f"Created project: {name} ({project.id})")
        
        return project
    
    def load_project(self, project_id: UUID) -> Optional[Project]:
        """Load a project by ID."""
        if project_id in self._projects_cache:
            return self._projects_cache[project_id]
        
        project_dir = self.projects_root / str(project_id)
        project_file = project_dir / "project.json"
        
        if not project_file.exists():
            logger.warning(f"Project not found: {project_id}")
            return None
        
        try:
            with open(project_file, "r") as f:
                data = json.load(f)
            
            project = Project(**data)
            project.project_path = project_dir
            self._projects_cache[project_id] = project
            return project
            
        except Exception as e:
            logger.error(f"Failed to load project {project_id}: {e}")
            return None
    
    def save_project(self, project: Project) -> bool:
        """Save project to disk."""
        try:
            project.touch()
            self._save_project_json(project)
            self._projects_cache[project.id] = project
            return True
        except Exception as e:
            logger.error(f"Failed to save project {project.id}: {e}")
            return False
    
    def delete_project(self, project_id: UUID, delete_files: bool = True) -> bool:
        """Delete a project."""
        project_dir = self.projects_root / str(project_id)
        
        try:
            if delete_files and project_dir.exists():
                shutil.rmtree(project_dir)
            
            if project_id in self._projects_cache:
                del self._projects_cache[project_id]
            
            logger.info(f"Deleted project: {project_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete project {project_id}: {e}")
            return False
    
    def list_projects(self) -> List[Project]:
        """List all projects."""
        projects = []
        
        for project_dir in self.projects_root.iterdir():
            if project_dir.is_dir():
                try:
                    project_id = UUID(project_dir.name)
                    project = self.load_project(project_id)
                    if project:
                        projects.append(project)
                except ValueError:
                    continue
        
        # Sort by modified date, newest first
        projects.sort(key=lambda p: p.modified_at, reverse=True)
        return projects
    
    def get_project_settings(self, project_id: UUID) -> ProjectSettings:
        """Get project settings."""
        settings_file = self.projects_root / str(project_id) / "settings.json"
        
        if settings_file.exists():
            try:
                with open(settings_file, "r") as f:
                    data = json.load(f)
                return ProjectSettings(**data)
            except Exception as e:
                logger.warning(f"Failed to load settings for {project_id}: {e}")
        
        return ProjectSettings()
    
    def save_project_settings(self, project_id: UUID, settings: ProjectSettings) -> bool:
        """Save project settings."""
        try:
            self._save_settings_json(project_id, settings)
            return True
        except Exception as e:
            logger.error(f"Failed to save settings for {project_id}: {e}")
            return False
    
    # -------------------------------------------------------------------------
    # Session operations
    # -------------------------------------------------------------------------
    
    def create_session(
        self,
        project_id: UUID,
        name: str,
        description: str = "",
    ) -> Optional[Session]:
        """Create a new session in a project."""
        project = self.load_project(project_id)
        if not project:
            return None
        
        session = Session(
            project_id=project_id,
            name=name,
            description=description,
        )
        
        # Create session directories
        session_dir = self.projects_root / str(project_id) / "sessions" / str(session.id)
        session_dir.mkdir(parents=True, exist_ok=True)
        
        raw_dir = session_dir / "raw"
        raw_dir.mkdir(exist_ok=True)
        
        keyframes_dir = session_dir / "keyframes"
        keyframes_dir.mkdir(exist_ok=True)
        
        output_dir = session_dir / "output"
        output_dir.mkdir(exist_ok=True)
        
        session.session_path = session_dir
        session.raw_frames_path = raw_dir
        session.keyframes_path = keyframes_dir
        session.output_path = output_dir
        
        # Save session
        self._save_session_json(session)
        
        # Add to project
        project.add_session(session.id)
        self.save_project(project)
        
        logger.info(f"Created session: {name} ({session.id}) in project {project.name}")
        return session
    
    def load_session(self, project_id: UUID, session_id: UUID) -> Optional[Session]:
        """Load a session by ID."""
        session_file = (
            self.projects_root / str(project_id) / "sessions" / 
            str(session_id) / "session.json"
        )
        
        if not session_file.exists():
            logger.warning(f"Session not found: {session_id}")
            return None
        
        try:
            with open(session_file, "r") as f:
                data = json.load(f)
            
            session = Session(**data)
            
            # Restore paths
            session_dir = session_file.parent
            session.session_path = session_dir
            session.raw_frames_path = session_dir / "raw"
            session.keyframes_path = session_dir / "keyframes"
            session.output_path = session_dir / "output"
            
            return session
            
        except Exception as e:
            logger.error(f"Failed to load session {session_id}: {e}")
            return None
    
    def save_session(self, session: Session) -> bool:
        """Save session to disk."""
        try:
            session.touch()
            self._save_session_json(session)
            return True
        except Exception as e:
            logger.error(f"Failed to save session {session.id}: {e}")
            return False
    
    def delete_session(
        self,
        project_id: UUID,
        session_id: UUID,
        delete_files: bool = True,
    ) -> bool:
        """Delete a session."""
        session_dir = (
            self.projects_root / str(project_id) / "sessions" / str(session_id)
        )
        
        try:
            if delete_files and session_dir.exists():
                shutil.rmtree(session_dir)
            
            # Remove from project
            project = self.load_project(project_id)
            if project:
                project.remove_session(session_id)
                self.save_project(project)
            
            logger.info(f"Deleted session: {session_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to delete session {session_id}: {e}")
            return False
    
    def list_sessions(self, project_id: UUID) -> List[Session]:
        """List all sessions in a project."""
        project = self.load_project(project_id)
        if not project:
            return []
        
        sessions = []
        for session_id in project.session_ids:
            session = self.load_session(project_id, session_id)
            if session:
                sessions.append(session)
        
        # Sort by created date, newest first
        sessions.sort(key=lambda s: s.created_at, reverse=True)
        return sessions
    
    # -------------------------------------------------------------------------
    # Internal helpers
    # -------------------------------------------------------------------------
    
    def _save_project_json(self, project: Project) -> None:
        """Save project JSON file."""
        project_file = self.projects_root / str(project.id) / "project.json"
        
        # Convert to dict, handling special types
        data = project.model_dump(mode="json")
        
        with open(project_file, "w") as f:
            json.dump(data, f, indent=2, default=str)
    
    def _save_settings_json(self, project_id: UUID, settings: ProjectSettings) -> None:
        """Save project settings JSON file."""
        settings_file = self.projects_root / str(project_id) / "settings.json"
        
        with open(settings_file, "w") as f:
            json.dump(settings.model_dump(), f, indent=2)
    
    def _save_session_json(self, session: Session) -> None:
        """Save session JSON file."""
        if not session.session_path:
            raise ValueError("Session has no path set")
        
        session_file = session.session_path / "session.json"
        data = session.model_dump(mode="json")
        
        with open(session_file, "w") as f:
            json.dump(data, f, indent=2, default=str)
    
    def get_project_dir(self, project_id: UUID) -> Path:
        """Get project directory path."""
        return self.projects_root / str(project_id)
    
    def get_session_dir(self, project_id: UUID, session_id: UUID) -> Path:
        """Get session directory path."""
        return self.projects_root / str(project_id) / "sessions" / str(session_id)

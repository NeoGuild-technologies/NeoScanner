"""
Project controller for project and session management.

Uses the core storage layer for persistence.
"""

from typing import Optional, List
from pathlib import Path
from uuid import UUID
from PySide6.QtCore import QObject, Property, Signal, Slot
from loguru import logger

from core.storage import ProjectStore
from models import Project, Session, ProjectStatus, SessionStatus


class ProjectController(QObject):
    """Project management controller exposed to QML."""
    
    # Signals
    projectsChanged = Signal()
    currentProjectChanged = Signal()
    currentSessionChanged = Signal()
    sessionsChanged = Signal()
    projectCreated = Signal(str)  # Project ID
    projectOpened = Signal(str)  # Project name
    sessionCreated = Signal(str)  # Session ID
    sessionOpened = Signal(str)  # Session name
    errorOccurred = Signal(str)
    
    def __init__(self, projects_root: Optional[Path] = None, parent=None):
        super().__init__(parent)
        
        # Default to ~/NeoScanner/projects
        if projects_root is None:
            projects_root = Path.home() / "NeoScanner" / "projects"
        
        self._store = ProjectStore(projects_root)
        self._projects: List[Project] = []
        self._current_project: Optional[Project] = None
        self._current_session: Optional[Session] = None
        self._sessions: List[Session] = []
        
        logger.debug(f"ProjectController initialized with root: {projects_root}")
        self._refresh_projects()
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(list, notify=projectsChanged)
    def projects(self) -> list:
        """List of all projects as dicts for QML."""
        return [self._project_to_dict(p) for p in self._projects]
    
    @Property("QVariant", notify=currentProjectChanged)
    def currentProject(self) -> Optional[dict]:
        """Currently open project as dict for QML."""
        if self._current_project:
            return self._project_to_dict(self._current_project)
        return None
    
    @Property("QVariant", notify=currentSessionChanged)
    def currentSession(self) -> Optional[dict]:
        """Currently active session as dict for QML."""
        if self._current_session:
            return self._session_to_dict(self._current_session)
        return None
    
    @Property(list, notify=sessionsChanged)
    def sessions(self) -> list:
        """Sessions in current project as dicts for QML."""
        return [self._session_to_dict(s) for s in self._sessions]
    
    @Property(bool, notify=currentProjectChanged)
    def hasOpenProject(self) -> bool:
        """Whether a project is currently open."""
        return self._current_project is not None
    
    @Property(bool, notify=currentSessionChanged)
    def hasActiveSession(self) -> bool:
        """Whether a session is currently active."""
        return self._current_session is not None
    
    @Property(str, notify=currentProjectChanged)
    def currentProjectId(self) -> str:
        """Current project ID as string."""
        if self._current_project:
            return str(self._current_project.id)
        return ""
    
    @Property(str, notify=currentSessionChanged)
    def currentSessionId(self) -> str:
        """Current session ID as string."""
        if self._current_session:
            return str(self._current_session.id)
        return ""
    
    # -------------------------------------------------------------------------
    # Project Slots (callable from QML)
    # -------------------------------------------------------------------------
    
    @Slot(str, str)
    def createProject(self, name: str, description: str = "") -> None:
        """Create a new project."""
        logger.info(f"Creating project: {name}")
        
        try:
            project = self._store.create_project(name, description)
            self._projects.insert(0, project)
            self.projectsChanged.emit()
            self.projectCreated.emit(str(project.id))
            
            # Auto-open the new project
            self.openProject(str(project.id))
            
        except Exception as e:
            logger.error(f"Failed to create project: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot(str)
    def openProject(self, project_id: str) -> None:
        """Open a project by ID."""
        logger.info(f"Opening project: {project_id}")
        
        try:
            uuid = UUID(project_id)
            project = self._store.load_project(uuid)
            
            if project is None:
                self.errorOccurred.emit(f"Project not found: {project_id}")
                return
            
            self._current_project = project
            self._current_session = None
            self._load_sessions()
            
            self.currentProjectChanged.emit()
            self.currentSessionChanged.emit()
            self.projectOpened.emit(project.name)
            
        except Exception as e:
            logger.error(f"Failed to open project: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot()
    def closeProject(self) -> None:
        """Close the current project."""
        if self._current_project:
            logger.info(f"Closing project: {self._current_project.name}")
            self._current_project = None
            self._current_session = None
            self._sessions = []
            self.currentProjectChanged.emit()
            self.currentSessionChanged.emit()
            self.sessionsChanged.emit()
    
    @Slot(str)
    def deleteProject(self, project_id: str) -> None:
        """Delete a project by ID."""
        logger.info(f"Deleting project: {project_id}")
        
        try:
            uuid = UUID(project_id)
            
            if self._store.delete_project(uuid):
                self._projects = [p for p in self._projects if p.id != uuid]
                
                if self._current_project and self._current_project.id == uuid:
                    self._current_project = None
                    self._current_session = None
                    self._sessions = []
                    self.currentProjectChanged.emit()
                    self.currentSessionChanged.emit()
                    self.sessionsChanged.emit()
                
                self.projectsChanged.emit()
            else:
                self.errorOccurred.emit("Failed to delete project")
                
        except Exception as e:
            logger.error(f"Failed to delete project: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot()
    def refreshProjects(self) -> None:
        """Reload projects from disk."""
        self._refresh_projects()
    
    # -------------------------------------------------------------------------
    # Session Slots
    # -------------------------------------------------------------------------
    
    @Slot(str, str)
    def createSession(self, name: str, description: str = "") -> None:
        """Create a new session in the current project."""
        if not self._current_project:
            self.errorOccurred.emit("No project open")
            return
        
        logger.info(f"Creating session: {name}")
        
        try:
            session = self._store.create_session(
                self._current_project.id, name, description
            )
            
            if session:
                self._sessions.insert(0, session)
                self.sessionsChanged.emit()
                self.sessionCreated.emit(str(session.id))
                
                # Auto-open the new session
                self.openSession(str(session.id))
            else:
                self.errorOccurred.emit("Failed to create session")
                
        except Exception as e:
            logger.error(f"Failed to create session: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot(str)
    def openSession(self, session_id: str) -> None:
        """Open a session by ID."""
        if not self._current_project:
            self.errorOccurred.emit("No project open")
            return
        
        logger.info(f"Opening session: {session_id}")
        
        try:
            uuid = UUID(session_id)
            session = self._store.load_session(self._current_project.id, uuid)
            
            if session is None:
                self.errorOccurred.emit(f"Session not found: {session_id}")
                return
            
            self._current_session = session
            self.currentSessionChanged.emit()
            self.sessionOpened.emit(session.name)
            
        except Exception as e:
            logger.error(f"Failed to open session: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot()
    def closeSession(self) -> None:
        """Close the current session."""
        if self._current_session:
            logger.info(f"Closing session: {self._current_session.name}")
            self._current_session = None
            self.currentSessionChanged.emit()
    
    @Slot(str)
    def deleteSession(self, session_id: str) -> None:
        """Delete a session by ID."""
        if not self._current_project:
            self.errorOccurred.emit("No project open")
            return
        
        logger.info(f"Deleting session: {session_id}")
        
        try:
            uuid = UUID(session_id)
            
            if self._store.delete_session(self._current_project.id, uuid):
                self._sessions = [s for s in self._sessions if s.id != uuid]
                
                if self._current_session and self._current_session.id == uuid:
                    self._current_session = None
                    self.currentSessionChanged.emit()
                
                self.sessionsChanged.emit()
            else:
                self.errorOccurred.emit("Failed to delete session")
                
        except Exception as e:
            logger.error(f"Failed to delete session: {e}")
            self.errorOccurred.emit(str(e))
    
    @Slot()
    def saveCurrentSession(self) -> None:
        """Save the current session."""
        if self._current_session:
            self._store.save_session(self._current_session)
    
    # -------------------------------------------------------------------------
    # Utility methods for other controllers and QML
    # -------------------------------------------------------------------------
    
    @Slot(result=str)
    def getCurrentSessionRawPath(self) -> str:
        """Get the raw frames path for current session (QML callable)."""
        path = self.get_current_session_raw_path()
        return str(path) if path else ""
    
    @Slot(result=str)
    def getCurrentSessionKeyframesPath(self) -> str:
        """Get the keyframes path for current session (QML callable)."""
        path = self.get_current_session_keyframes_path()
        return str(path) if path else ""
    
    @Slot(result=str)
    def getCurrentSessionOutputPath(self) -> str:
        """Get the output path for current session (QML callable)."""
        path = self.get_current_session_output_path()
        return str(path) if path else ""
    
    def get_current_session_raw_path(self) -> Optional[Path]:
        """Get the raw frames path for current session."""
        if self._current_session and self._current_session.raw_frames_path:
            return self._current_session.raw_frames_path
        return None
    
    def get_current_session_keyframes_path(self) -> Optional[Path]:
        """Get the keyframes path for current session."""
        if self._current_session and self._current_session.keyframes_path:
            return self._current_session.keyframes_path
        return None
    
    def get_current_session_output_path(self) -> Optional[Path]:
        """Get the output path for current session."""
        if self._current_session and self._current_session.output_path:
            return self._current_session.output_path
        return None
    
    def update_session_status(self, status: SessionStatus) -> None:
        """Update current session status."""
        if self._current_session:
            self._current_session.status = status
            self._store.save_session(self._current_session)
            self.currentSessionChanged.emit()
    
    # -------------------------------------------------------------------------
    # Internal methods
    # -------------------------------------------------------------------------
    
    def _refresh_projects(self) -> None:
        """Load all projects from storage."""
        self._projects = self._store.list_projects()
        self.projectsChanged.emit()
        logger.info(f"Loaded {len(self._projects)} project(s)")
    
    def _load_sessions(self) -> None:
        """Load sessions for current project."""
        if self._current_project:
            self._sessions = self._store.list_sessions(self._current_project.id)
        else:
            self._sessions = []
        self.sessionsChanged.emit()
        logger.info(f"Loaded {len(self._sessions)} session(s)")
    
    def _project_to_dict(self, project: Project) -> dict:
        """Convert Project to dict for QML."""
        return {
            "id": str(project.id),
            "name": project.name,
            "description": project.description,
            "status": project.status.value,
            "created": project.created_at.isoformat(),
            "modified": project.modified_at.isoformat(),
            "sessionCount": project.session_count,
            "path": str(project.project_path) if project.project_path else "",
        }
    
    def _session_to_dict(self, session: Session) -> dict:
        """Convert Session to dict for QML."""
        return {
            "id": str(session.id),
            "projectId": str(session.project_id),
            "name": session.name,
            "description": session.description,
            "status": session.status.value,
            "created": session.created_at.isoformat(),
            "modified": session.modified_at.isoformat(),
            "keyframeCount": session.keyframe_count,
            "hasDepth": session.has_depth,
            "hasReconstruction": session.has_successful_reconstruction,
            "path": str(session.session_path) if session.session_path else "",
        }

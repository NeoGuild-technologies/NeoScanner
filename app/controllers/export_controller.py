"""
Export controller for 3D model export workflow.

Provides QML interface for exporting meshes and point clouds
to various formats (STL, PLY, OBJ, GLB).
"""

from typing import Optional, List
from pathlib import Path
from PySide6.QtCore import QObject, Property, Signal, Slot, QThread
from PySide6.QtGui import QDesktopServices
from PySide6.QtCore import QUrl
from loguru import logger
import open3d as o3d

from core.export import (
    ExportFormat,
    ExportOptions,
    ExportResult,
    ExportRegistry,
    export_mesh,
    export_point_cloud,
)


class ExportWorker(QThread):
    """Background worker for export operations."""
    
    finished = Signal(bool, str, str)  # success, output_path, error_message
    progress = Signal(int)  # progress 0-100
    
    def __init__(
        self,
        mesh: Optional[o3d.geometry.TriangleMesh],
        point_cloud: Optional[o3d.geometry.PointCloud],
        output_path: str,
        format_str: str,
        options: ExportOptions,
    ):
        super().__init__()
        self._mesh = mesh
        self._point_cloud = point_cloud
        self._output_path = output_path
        self._format_str = format_str
        self._options = options
    
    def run(self):
        """Execute export in background thread."""
        try:
            self.progress.emit(10)
            
            if self._mesh is not None:
                result = export_mesh(
                    self._mesh,
                    self._output_path,
                    format=self._format_str,
                    options=self._options,
                )
            elif self._point_cloud is not None:
                result = export_point_cloud(
                    self._point_cloud,
                    self._output_path,
                    format=self._format_str,
                    options=self._options,
                )
            else:
                self.finished.emit(False, "", "No mesh or point cloud to export")
                return
            
            self.progress.emit(90)
            
            if result.success:
                self.finished.emit(True, str(result.output_path), "")
            else:
                self.finished.emit(False, "", result.error_message or "Export failed")
                
        except Exception as e:
            logger.error(f"Export worker error: {e}", exc_info=True)
            self.finished.emit(False, "", str(e))
        
        self.progress.emit(100)


class ExportController(QObject):
    """
    Export controller exposed to QML.
    
    Manages 3D model export with format selection, options,
    and progress feedback.
    
    Properties:
        availableFormats: List of available export formats
        isExporting: Whether an export is in progress
        lastExportPath: Path of the last successful export
        
    Signals:
        exportStarted: Emitted when export begins
        exportFinished: Emitted when export completes (success, path, error)
        exportProgress: Emitted with progress updates (0-100)
        
    Slots:
        exportMesh: Export a mesh to file
        exportPointCloud: Export a point cloud to file
        getFormatInfo: Get info about a format
        openExportFolder: Open the folder containing the last export
    """
    
    # Signals
    exportStarted = Signal()
    exportFinished = Signal(bool, str, str)  # success, path, error
    exportProgress = Signal(int)
    exportingChanged = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        self._is_exporting = False
        self._last_export_path: Optional[str] = None
        self._current_worker: Optional[ExportWorker] = None
        
        # Cache mesh/point cloud for export
        self._mesh: Optional[o3d.geometry.TriangleMesh] = None
        self._point_cloud: Optional[o3d.geometry.PointCloud] = None
        
        logger.debug("ExportController initialized")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(list, constant=True)
    def availableFormats(self) -> List[str]:
        """List of available export format strings."""
        return [fmt.value for fmt in ExportRegistry.get_available_formats()]
    
    @Property(list, constant=True)
    def meshFormats(self) -> List[str]:
        """List of formats supporting mesh export."""
        return [fmt.value for fmt in ExportRegistry.get_mesh_formats()]
    
    @Property(list, constant=True)
    def pointCloudFormats(self) -> List[str]:
        """List of formats supporting point cloud export."""
        return [fmt.value for fmt in ExportRegistry.get_point_cloud_formats()]
    
    @Property(bool, notify=exportingChanged)
    def isExporting(self) -> bool:
        """Whether an export is currently in progress."""
        return self._is_exporting
    
    @Property(str, notify=exportFinished)
    def lastExportPath(self) -> str:
        """Path of the last successful export."""
        return self._last_export_path or ""
    
    @Property(bool, notify=exportFinished)
    def hasMesh(self) -> bool:
        """Whether a mesh is available for export."""
        return self._mesh is not None
    
    @Property(bool, notify=exportFinished)
    def hasPointCloud(self) -> bool:
        """Whether a point cloud is available for export."""
        return self._point_cloud is not None
    
    # -------------------------------------------------------------------------
    # Data setters (called from other controllers)
    # -------------------------------------------------------------------------
    
    def setMesh(self, mesh: Optional[o3d.geometry.TriangleMesh]) -> None:
        """Set mesh for export."""
        self._mesh = mesh
        logger.debug(f"Mesh set for export: {mesh is not None}")
    
    def setPointCloud(self, pcd: Optional[o3d.geometry.PointCloud]) -> None:
        """Set point cloud for export."""
        self._point_cloud = pcd
        logger.debug(f"Point cloud set for export: {pcd is not None}")
    
    # -------------------------------------------------------------------------
    # Slots (callable from QML)
    # -------------------------------------------------------------------------
    
    @Slot(str, str, "QVariantMap", result=bool)
    def exportMesh(self, output_path: str, format_str: str, options_dict: dict) -> bool:
        """
        Export mesh to file.
        
        Args:
            output_path: Output file path
            format_str: Export format (e.g., "stl", "ply", "obj", "glb")
            options_dict: Export options dictionary:
                - upAxis: "Y" or "Z"
                - scale: float scale factor
                - centerOrigin: bool
                - simplify: bool
                - targetFaces: int
                - binary: bool
                
        Returns:
            True if export was started successfully
        """
        if self._is_exporting:
            logger.warning("Export already in progress")
            return False
        
        if self._mesh is None:
            logger.error("No mesh to export")
            self.exportFinished.emit(False, "", "No mesh available for export")
            return False
        
        # Build options
        options = self._build_options(options_dict)
        
        # Start export in background
        return self._start_export(
            mesh=self._mesh,
            point_cloud=None,
            output_path=output_path,
            format_str=format_str,
            options=options,
        )
    
    @Slot(str, str, "QVariantMap", result=bool)
    def exportPointCloud(self, output_path: str, format_str: str, options_dict: dict) -> bool:
        """
        Export point cloud to file.
        
        Args:
            output_path: Output file path
            format_str: Export format (e.g., "ply")
            options_dict: Export options dictionary
                
        Returns:
            True if export was started successfully
        """
        if self._is_exporting:
            logger.warning("Export already in progress")
            return False
        
        if self._point_cloud is None:
            logger.error("No point cloud to export")
            self.exportFinished.emit(False, "", "No point cloud available for export")
            return False
        
        # Build options
        options = self._build_options(options_dict)
        
        # Start export in background
        return self._start_export(
            mesh=None,
            point_cloud=self._point_cloud,
            output_path=output_path,
            format_str=format_str,
            options=options,
        )
    
    @Slot(str, result=bool)
    def exportMeshSimple(self, output_path: str) -> bool:
        """
        Export mesh with default options (format auto-detected from path).
        
        Args:
            output_path: Output file path with extension
            
        Returns:
            True if export was started
        """
        return self.exportMesh(output_path, "", {})
    
    @Slot(str, result=bool)
    def exportPointCloudSimple(self, output_path: str) -> bool:
        """
        Export point cloud with default options.
        
        Args:
            output_path: Output file path with extension
            
        Returns:
            True if export was started
        """
        return self.exportPointCloud(output_path, "", {})
    
    @Slot(str, result="QVariantMap")
    def getFormatInfo(self, format_str: str) -> dict:
        """
        Get information about an export format.
        
        Args:
            format_str: Format string (e.g., "stl")
            
        Returns:
            Dict with format capabilities
        """
        try:
            fmt = ExportFormat(format_str.lower())
            return ExportRegistry.get_format_info(fmt)
        except ValueError:
            return {}
    
    @Slot(result="QVariantList")
    def getAllFormatInfo(self) -> List[dict]:
        """Get information about all formats."""
        return ExportRegistry.get_all_format_info()
    
    @Slot()
    def openExportFolder(self) -> None:
        """Open the folder containing the last export."""
        if self._last_export_path:
            folder = Path(self._last_export_path).parent
            QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))
    
    @Slot()
    def openLastExport(self) -> None:
        """Open the last exported file."""
        if self._last_export_path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self._last_export_path))
    
    @Slot()
    def cancelExport(self) -> None:
        """Cancel the current export (if possible)."""
        if self._current_worker and self._current_worker.isRunning():
            self._current_worker.terminate()
            self._current_worker.wait()
            self._is_exporting = False
            self.exportingChanged.emit()
            self.exportFinished.emit(False, "", "Export cancelled")
    
    # -------------------------------------------------------------------------
    # Cleanup
    # -------------------------------------------------------------------------
    
    def cleanup(self) -> None:
        """Clean up resources before shutdown."""
        logger.debug("ExportController cleanup")
        
        if self._current_worker and self._current_worker.isRunning():
            self._current_worker.terminate()
            self._current_worker.wait()
        
        self._mesh = None
        self._point_cloud = None
    
    # -------------------------------------------------------------------------
    # Internal methods
    # -------------------------------------------------------------------------
    
    def _build_options(self, options_dict: dict) -> ExportOptions:
        """Build ExportOptions from QML dictionary."""
        options = ExportOptions()
        
        if "upAxis" in options_dict:
            options.up_axis = options_dict["upAxis"]
        if "scale" in options_dict:
            options.scale = float(options_dict["scale"])
        if "centerOrigin" in options_dict:
            options.center_origin = bool(options_dict["centerOrigin"])
        if "simplify" in options_dict:
            options.simplify = bool(options_dict["simplify"])
        if "targetFaces" in options_dict:
            options.target_faces = int(options_dict["targetFaces"])
        if "binary" in options_dict:
            options.binary = bool(options_dict["binary"])
        if "includeColors" in options_dict:
            options.include_vertex_colors = bool(options_dict["includeColors"])
        if "includeNormals" in options_dict:
            options.include_normals = bool(options_dict["includeNormals"])
        
        # Preset shortcuts
        if options_dict.get("preset") == "3dPrinting":
            options = options.for_3d_printing()
        elif options_dict.get("preset") == "web":
            options = options.for_web()
        
        return options
    
    def _start_export(
        self,
        mesh: Optional[o3d.geometry.TriangleMesh],
        point_cloud: Optional[o3d.geometry.PointCloud],
        output_path: str,
        format_str: str,
        options: ExportOptions,
    ) -> bool:
        """Start background export."""
        logger.info(f"Starting export to {output_path} (format: {format_str or 'auto'})")
        
        self._is_exporting = True
        self.exportingChanged.emit()
        self.exportStarted.emit()
        
        # Create worker
        self._current_worker = ExportWorker(
            mesh=mesh,
            point_cloud=point_cloud,
            output_path=output_path,
            format_str=format_str,
            options=options,
        )
        
        # Connect signals
        self._current_worker.finished.connect(self._on_export_finished)
        self._current_worker.progress.connect(self.exportProgress.emit)
        
        # Start
        self._current_worker.start()
        
        return True
    
    def _on_export_finished(self, success: bool, output_path: str, error: str) -> None:
        """Handle export completion."""
        self._is_exporting = False
        self.exportingChanged.emit()
        
        if success:
            self._last_export_path = output_path
            logger.info(f"Export completed: {output_path}")
        else:
            logger.error(f"Export failed: {error}")
        
        self.exportFinished.emit(success, output_path, error)
        
        # Clean up worker
        if self._current_worker:
            self._current_worker.deleteLater()
            self._current_worker = None

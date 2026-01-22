"""
PLY (Polygon File Format) exporter.

Exports both meshes and point clouds in PLY format.
Supports vertex colors, normals, and binary/ASCII output.
"""

import logging
from pathlib import Path
from typing import Optional

import numpy as np
import open3d as o3d

from .base import Exporter, ExportFormat, ExportOptions, ExportResult

logger = logging.getLogger(__name__)


class PLYExporter(Exporter):
    """
    PLY mesh and point cloud exporter.
    
    Features:
    - Mesh export with vertex colors and normals
    - Point cloud export with colors and normals
    - Binary (default) and ASCII formats
    - Open3D-based for reliable output
    
    PLY is ideal for archival and editing because it:
    - Supports both mesh and point cloud data
    - Preserves vertex colors
    - Is widely supported by 3D software
    - Has efficient binary format
    
    Usage:
        exporter = PLYExporter()
        
        # Export mesh
        result = exporter.export_mesh(mesh, Path("model.ply"))
        
        # Export point cloud
        result = exporter.export_point_cloud(pcd, Path("points.ply"))
    """
    
    @property
    def format(self) -> ExportFormat:
        return ExportFormat.PLY
    
    @property
    def format_name(self) -> str:
        return "PLY (Polygon File Format)"
    
    @property
    def file_extension(self) -> str:
        return "ply"
    
    @property
    def supports_mesh(self) -> bool:
        return True
    
    @property
    def supports_point_cloud(self) -> bool:
        return True
    
    @property
    def supports_vertex_colors(self) -> bool:
        return True
    
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export mesh to PLY format.
        
        Args:
            mesh: Open3D TriangleMesh
            output_path: Output file path
            options: Export options
            
        Returns:
            ExportResult with success status
        """
        options = options or ExportOptions()
        output_path = Path(output_path)
        
        # Ensure .ply extension
        if output_path.suffix.lower() != ".ply":
            output_path = output_path.with_suffix(".ply")
        
        # Create output directory
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Prepare mesh
            processed = self._prepare_mesh(mesh, options)
            
            vertices = np.asarray(processed.vertices)
            triangles = np.asarray(processed.triangles)
            
            if len(vertices) == 0:
                return ExportResult(
                    success=False,
                    error_message="Mesh has no vertices to export",
                )
            
            # Determine write options
            write_ascii = not options.binary
            
            # Use Open3D's PLY writer
            success = o3d.io.write_triangle_mesh(
                str(output_path),
                processed,
                write_ascii=write_ascii,
                write_vertex_normals=options.include_normals and processed.has_vertex_normals(),
                write_vertex_colors=options.include_vertex_colors and processed.has_vertex_colors(),
            )
            
            if not success:
                return ExportResult(
                    success=False,
                    error_message="Open3D failed to write PLY file",
                )
            
            file_size = self._get_file_size(output_path)
            
            logger.info(
                f"Exported PLY mesh: {len(vertices)} vertices, "
                f"{len(triangles)} triangles, {file_size / 1024:.1f} KB"
            )
            
            return ExportResult(
                success=True,
                output_path=output_path,
                vertex_count=len(vertices),
                face_count=len(triangles),
                file_size_bytes=file_size,
            )
            
        except Exception as e:
            logger.error(f"PLY mesh export failed: {e}", exc_info=True)
            return ExportResult(
                success=False,
                error_message=str(e),
            )
    
    def export_point_cloud(
        self,
        point_cloud: o3d.geometry.PointCloud,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export point cloud to PLY format.
        
        Args:
            point_cloud: Open3D PointCloud
            output_path: Output file path
            options: Export options
            
        Returns:
            ExportResult with success status
        """
        options = options or ExportOptions()
        output_path = Path(output_path)
        
        # Ensure .ply extension
        if output_path.suffix.lower() != ".ply":
            output_path = output_path.with_suffix(".ply")
        
        # Create output directory
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Prepare point cloud
            processed = self._prepare_point_cloud(point_cloud, options)
            
            points = np.asarray(processed.points)
            
            if len(points) == 0:
                return ExportResult(
                    success=False,
                    error_message="Point cloud has no points to export",
                )
            
            # Determine write options
            write_ascii = not options.binary
            
            # Use Open3D's PLY writer
            success = o3d.io.write_point_cloud(
                str(output_path),
                processed,
                write_ascii=write_ascii,
            )
            
            if not success:
                return ExportResult(
                    success=False,
                    error_message="Open3D failed to write PLY file",
                )
            
            file_size = self._get_file_size(output_path)
            
            logger.info(
                f"Exported PLY point cloud: {len(points)} points, "
                f"{file_size / 1024:.1f} KB"
            )
            
            return ExportResult(
                success=True,
                output_path=output_path,
                point_count=len(points),
                file_size_bytes=file_size,
            )
            
        except Exception as e:
            logger.error(f"PLY point cloud export failed: {e}", exc_info=True)
            return ExportResult(
                success=False,
                error_message=str(e),
            )

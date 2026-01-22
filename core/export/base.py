"""
Export system base types and abstract interface.

Defines the common interface for all mesh and point cloud exporters.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Optional, List, Tuple
import logging

import numpy as np
from numpy.typing import NDArray
import open3d as o3d

logger = logging.getLogger(__name__)


class ExportFormat(str, Enum):
    """Supported export formats."""
    STL = "stl"      # 3D printing (mesh only)
    PLY = "ply"      # Point cloud + mesh with colors
    OBJ = "obj"      # Mesh with materials/textures
    GLB = "glb"      # Web/AR (single binary file)
    GLTF = "gltf"    # Web/AR (separate files)


@dataclass
class ExportOptions:
    """
    Options for mesh/point cloud export.
    
    Controls coordinate systems, processing, and format-specific settings.
    """
    # Coordinate system transformation
    up_axis: str = "Y"        # "Y" (default, matches most 3D software) or "Z" (CAD)
    scale: float = 1.0        # Scale factor (1.0 = meters, 1000.0 = millimeters)
    center_origin: bool = False  # Center mesh at origin
    
    # Mesh processing (applied before export)
    simplify: bool = False
    target_faces: int = 100000
    smooth: bool = False
    smooth_iterations: int = 1
    compute_normals: bool = True
    
    # Colors and textures
    include_vertex_colors: bool = True
    include_normals: bool = True
    
    # Format-specific options
    binary: bool = True       # Binary vs ASCII (STL, PLY)
    
    # STL-specific
    stl_ascii: bool = False   # Force ASCII STL
    
    # OBJ-specific
    obj_write_mtl: bool = True   # Write .mtl material file
    obj_triangulate: bool = True  # Ensure triangulated output
    
    # GLB/GLTF-specific
    glb_embed_textures: bool = True
    gltf_separate_files: bool = False  # False = .glb, True = .gltf + .bin
    
    def for_3d_printing(self) -> "ExportOptions":
        """Create options optimized for 3D printing."""
        return ExportOptions(
            up_axis="Z",           # Most slicers use Z-up
            scale=1000.0,          # Export in millimeters
            center_origin=True,
            simplify=False,        # Keep detail for printing
            compute_normals=True,
            binary=True,           # Smaller files
        )
    
    def for_web(self) -> "ExportOptions":
        """Create options optimized for web/AR viewing."""
        return ExportOptions(
            up_axis="Y",           # Three.js, Babylon.js use Y-up
            scale=1.0,
            center_origin=True,
            simplify=True,         # Reduce for web performance
            target_faces=50000,
            include_vertex_colors=True,
            binary=True,
            glb_embed_textures=True,
        )


@dataclass
class ExportResult:
    """Result of an export operation."""
    success: bool
    output_path: Optional[Path] = None
    
    # Additional output files (e.g., .mtl for OBJ)
    additional_files: List[Path] = field(default_factory=list)
    
    # Statistics
    vertex_count: int = 0
    face_count: int = 0
    point_count: int = 0
    file_size_bytes: int = 0
    
    # Error information
    error_message: Optional[str] = None
    
    @property
    def file_size_mb(self) -> float:
        """File size in megabytes."""
        return self.file_size_bytes / (1024 * 1024)


class Exporter(ABC):
    """
    Abstract base class for mesh/point cloud exporters.
    
    Subclasses implement format-specific export logic for
    STL, PLY, OBJ, GLB, etc.
    """
    
    @property
    @abstractmethod
    def format(self) -> ExportFormat:
        """Export format handled by this exporter."""
        pass
    
    @property
    @abstractmethod
    def format_name(self) -> str:
        """Human-readable format name."""
        pass
    
    @property
    @abstractmethod
    def file_extension(self) -> str:
        """File extension without dot (e.g., 'stl')."""
        pass
    
    @property
    @abstractmethod
    def supports_mesh(self) -> bool:
        """Whether this format supports mesh export."""
        pass
    
    @property
    @abstractmethod
    def supports_point_cloud(self) -> bool:
        """Whether this format supports point cloud export."""
        pass
    
    @property
    @abstractmethod
    def supports_vertex_colors(self) -> bool:
        """Whether this format supports vertex colors."""
        pass
    
    @property
    def supports_textures(self) -> bool:
        """Whether this format supports textures."""
        return False
    
    @abstractmethod
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export a triangle mesh to file.
        
        Args:
            mesh: Open3D TriangleMesh to export
            output_path: Output file path
            options: Export options (uses defaults if None)
            
        Returns:
            ExportResult with success status and file info
        """
        pass
    
    def export_point_cloud(
        self,
        point_cloud: o3d.geometry.PointCloud,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export a point cloud to file.
        
        Default implementation returns failure for formats that
        don't support point clouds.
        
        Args:
            point_cloud: Open3D PointCloud to export
            output_path: Output file path
            options: Export options
            
        Returns:
            ExportResult with success status
        """
        return ExportResult(
            success=False,
            error_message=f"{self.format_name} does not support point cloud export",
        )
    
    def _prepare_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        options: ExportOptions,
    ) -> o3d.geometry.TriangleMesh:
        """
        Apply preprocessing to mesh based on options.
        
        Args:
            mesh: Input mesh
            options: Export options
            
        Returns:
            Processed mesh (may be a copy)
        """
        # Work on a copy to avoid modifying original
        result = o3d.geometry.TriangleMesh(mesh)
        
        # Compute normals if needed
        if options.compute_normals and not result.has_vertex_normals():
            result.compute_vertex_normals()
        
        # Simplify mesh
        if options.simplify and len(result.triangles) > options.target_faces:
            result = result.simplify_quadric_decimation(options.target_faces)
            result.compute_vertex_normals()
        
        # Smooth mesh
        if options.smooth and options.smooth_iterations > 0:
            result = result.filter_smooth_simple(
                number_of_iterations=options.smooth_iterations
            )
            result.compute_vertex_normals()
        
        # Center at origin
        if options.center_origin:
            center = result.get_center()
            result.translate(-center)
        
        # Apply scale
        if options.scale != 1.0:
            result.scale(options.scale, center=(0, 0, 0))
        
        # Transform coordinate system
        if options.up_axis == "Z":
            # Convert Y-up to Z-up: rotate -90 degrees around X
            R = result.get_rotation_matrix_from_xyz((-np.pi/2, 0, 0))
            result.rotate(R, center=(0, 0, 0))
        
        return result
    
    def _prepare_point_cloud(
        self,
        pcd: o3d.geometry.PointCloud,
        options: ExportOptions,
    ) -> o3d.geometry.PointCloud:
        """
        Apply preprocessing to point cloud based on options.
        
        Args:
            pcd: Input point cloud
            options: Export options
            
        Returns:
            Processed point cloud (may be a copy)
        """
        # Work on a copy
        result = o3d.geometry.PointCloud(pcd)
        
        # Compute normals if needed and requested
        if options.include_normals and not result.has_normals():
            result.estimate_normals()
        
        # Center at origin
        if options.center_origin:
            center = result.get_center()
            result.translate(-center)
        
        # Apply scale
        if options.scale != 1.0:
            result.scale(options.scale, center=(0, 0, 0))
        
        # Transform coordinate system
        if options.up_axis == "Z":
            R = result.get_rotation_matrix_from_xyz((-np.pi/2, 0, 0))
            result.rotate(R, center=(0, 0, 0))
        
        return result
    
    def _get_file_size(self, path: Path) -> int:
        """Get file size in bytes."""
        try:
            return path.stat().st_size
        except Exception:
            return 0

"""
STL (Stereolithography) exporter.

Exports triangle meshes in STL format for 3D printing.
Supports both binary (default) and ASCII output.
"""

import logging
import struct
from pathlib import Path
from typing import Optional

import numpy as np
import open3d as o3d

from .base import Exporter, ExportFormat, ExportOptions, ExportResult

logger = logging.getLogger(__name__)


class STLExporter(Exporter):
    """
    STL mesh exporter for 3D printing.
    
    Features:
    - Binary STL (default) for compact files
    - ASCII STL for debugging/compatibility
    - Automatic normal computation
    - Coordinate system transformation (Y-up to Z-up)
    - Scale conversion (meters to millimeters)
    
    Usage:
        exporter = STLExporter()
        result = exporter.export_mesh(
            mesh,
            Path("model.stl"),
            ExportOptions(scale=1000.0, up_axis="Z")
        )
    """
    
    @property
    def format(self) -> ExportFormat:
        return ExportFormat.STL
    
    @property
    def format_name(self) -> str:
        return "STL (Stereolithography)"
    
    @property
    def file_extension(self) -> str:
        return "stl"
    
    @property
    def supports_mesh(self) -> bool:
        return True
    
    @property
    def supports_point_cloud(self) -> bool:
        return False
    
    @property
    def supports_vertex_colors(self) -> bool:
        return False  # STL doesn't support colors
    
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export mesh to STL format.
        
        Args:
            mesh: Open3D TriangleMesh
            output_path: Output file path (should end with .stl)
            options: Export options (binary, scale, coordinate system)
            
        Returns:
            ExportResult with success status and file info
        """
        options = options or ExportOptions()
        output_path = Path(output_path)
        
        # Ensure .stl extension
        if output_path.suffix.lower() != ".stl":
            output_path = output_path.with_suffix(".stl")
        
        # Create output directory if needed
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Prepare mesh (apply transforms, compute normals)
            processed = self._prepare_mesh(mesh, options)
            
            # Get vertices and triangles
            vertices = np.asarray(processed.vertices)
            triangles = np.asarray(processed.triangles)
            
            if len(triangles) == 0:
                return ExportResult(
                    success=False,
                    error_message="Mesh has no triangles to export",
                )
            
            # Compute triangle normals if not available
            if processed.has_triangle_normals():
                normals = np.asarray(processed.triangle_normals)
            else:
                processed.compute_triangle_normals()
                normals = np.asarray(processed.triangle_normals)
            
            # Choose ASCII or binary
            use_ascii = options.stl_ascii or (not options.binary)
            
            if use_ascii:
                self._write_ascii_stl(output_path, vertices, triangles, normals)
            else:
                self._write_binary_stl(output_path, vertices, triangles, normals)
            
            # Get file size
            file_size = self._get_file_size(output_path)
            
            logger.info(
                f"Exported STL: {len(triangles)} triangles, "
                f"{file_size / 1024:.1f} KB "
                f"({'ASCII' if use_ascii else 'binary'})"
            )
            
            return ExportResult(
                success=True,
                output_path=output_path,
                vertex_count=len(vertices),
                face_count=len(triangles),
                file_size_bytes=file_size,
            )
            
        except Exception as e:
            logger.error(f"STL export failed: {e}", exc_info=True)
            return ExportResult(
                success=False,
                error_message=str(e),
            )
    
    def _write_binary_stl(
        self,
        path: Path,
        vertices: np.ndarray,
        triangles: np.ndarray,
        normals: np.ndarray,
    ) -> None:
        """Write binary STL file."""
        with open(path, 'wb') as f:
            # 80-byte header
            header = b"Binary STL exported by NeoScanner" + b'\0' * (80 - 34)
            f.write(header)
            
            # Number of triangles (uint32)
            num_triangles = len(triangles)
            f.write(struct.pack('<I', num_triangles))
            
            # Write each triangle
            for i, tri in enumerate(triangles):
                # Normal vector (3 floats)
                normal = normals[i] if i < len(normals) else np.array([0, 0, 1])
                f.write(struct.pack('<3f', *normal))
                
                # Vertex 1, 2, 3 (3x3 floats)
                for vi in tri:
                    f.write(struct.pack('<3f', *vertices[vi]))
                
                # Attribute byte count (uint16, usually 0)
                f.write(struct.pack('<H', 0))
    
    def _write_ascii_stl(
        self,
        path: Path,
        vertices: np.ndarray,
        triangles: np.ndarray,
        normals: np.ndarray,
    ) -> None:
        """Write ASCII STL file."""
        with open(path, 'w') as f:
            f.write("solid NeoScanner\n")
            
            for i, tri in enumerate(triangles):
                # Normal
                normal = normals[i] if i < len(normals) else np.array([0, 0, 1])
                f.write(f"  facet normal {normal[0]:.6e} {normal[1]:.6e} {normal[2]:.6e}\n")
                f.write("    outer loop\n")
                
                # Vertices
                for vi in tri:
                    v = vertices[vi]
                    f.write(f"      vertex {v[0]:.6e} {v[1]:.6e} {v[2]:.6e}\n")
                
                f.write("    endloop\n")
                f.write("  endfacet\n")
            
            f.write("endsolid NeoScanner\n")

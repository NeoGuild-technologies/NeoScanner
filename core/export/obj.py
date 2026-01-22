"""
OBJ (Wavefront) exporter.

Exports meshes in OBJ format with optional MTL material file.
Supports vertex colors exported as materials.
"""

import logging
from pathlib import Path
from typing import Optional, List

import numpy as np
import open3d as o3d

from .base import Exporter, ExportFormat, ExportOptions, ExportResult

logger = logging.getLogger(__name__)


class OBJExporter(Exporter):
    """
    OBJ mesh exporter with material support.
    
    Features:
    - Standard OBJ mesh format
    - Optional MTL material file for vertex colors
    - Vertex normals
    - Triangulated output
    - Compatible with Blender, Maya, etc.
    
    OBJ is ideal for:
    - 3D modeling software (Blender, Maya, 3ds Max)
    - Simple text-based format for inspection
    - Material and texture support
    
    Usage:
        exporter = OBJExporter()
        result = exporter.export_mesh(
            mesh,
            Path("model.obj"),
            ExportOptions(obj_write_mtl=True)
        )
    """
    
    @property
    def format(self) -> ExportFormat:
        return ExportFormat.OBJ
    
    @property
    def format_name(self) -> str:
        return "OBJ (Wavefront)"
    
    @property
    def file_extension(self) -> str:
        return "obj"
    
    @property
    def supports_mesh(self) -> bool:
        return True
    
    @property
    def supports_point_cloud(self) -> bool:
        return False
    
    @property
    def supports_vertex_colors(self) -> bool:
        return True  # Via MTL file
    
    @property
    def supports_textures(self) -> bool:
        return True
    
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export mesh to OBJ format.
        
        Args:
            mesh: Open3D TriangleMesh
            output_path: Output file path
            options: Export options
            
        Returns:
            ExportResult with success status and list of files
        """
        options = options or ExportOptions()
        output_path = Path(output_path)
        
        # Ensure .obj extension
        if output_path.suffix.lower() != ".obj":
            output_path = output_path.with_suffix(".obj")
        
        # Create output directory
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        # MTL file path
        mtl_path = output_path.with_suffix(".mtl")
        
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
            
            # Get normals if available
            has_normals = options.include_normals and processed.has_vertex_normals()
            normals = np.asarray(processed.vertex_normals) if has_normals else None
            
            # Get colors if available
            has_colors = options.include_vertex_colors and processed.has_vertex_colors()
            colors = np.asarray(processed.vertex_colors) if has_colors else None
            
            # Write MTL file if we have colors
            additional_files = []
            material_name = None
            
            if options.obj_write_mtl and has_colors:
                material_name = "NeoScanner_Material"
                self._write_mtl_file(mtl_path, material_name, colors)
                additional_files.append(mtl_path)
            
            # Write OBJ file
            self._write_obj_file(
                output_path,
                vertices,
                triangles,
                normals,
                mtl_path.name if material_name else None,
                material_name,
            )
            
            file_size = self._get_file_size(output_path)
            total_size = file_size + sum(self._get_file_size(f) for f in additional_files)
            
            logger.info(
                f"Exported OBJ: {len(vertices)} vertices, "
                f"{len(triangles)} triangles, {total_size / 1024:.1f} KB"
            )
            
            return ExportResult(
                success=True,
                output_path=output_path,
                additional_files=additional_files,
                vertex_count=len(vertices),
                face_count=len(triangles),
                file_size_bytes=file_size,
            )
            
        except Exception as e:
            logger.error(f"OBJ export failed: {e}", exc_info=True)
            return ExportResult(
                success=False,
                error_message=str(e),
            )
    
    def _write_obj_file(
        self,
        path: Path,
        vertices: np.ndarray,
        triangles: np.ndarray,
        normals: Optional[np.ndarray],
        mtl_filename: Optional[str],
        material_name: Optional[str],
    ) -> None:
        """Write OBJ file."""
        with open(path, 'w') as f:
            # Header
            f.write("# OBJ file exported by NeoScanner\n")
            f.write(f"# Vertices: {len(vertices)}\n")
            f.write(f"# Faces: {len(triangles)}\n\n")
            
            # Reference MTL file
            if mtl_filename:
                f.write(f"mtllib {mtl_filename}\n\n")
            
            # Vertices
            f.write("# Vertices\n")
            for v in vertices:
                f.write(f"v {v[0]:.6f} {v[1]:.6f} {v[2]:.6f}\n")
            f.write("\n")
            
            # Vertex normals
            if normals is not None and len(normals) > 0:
                f.write("# Vertex normals\n")
                for n in normals:
                    f.write(f"vn {n[0]:.6f} {n[1]:.6f} {n[2]:.6f}\n")
                f.write("\n")
            
            # Use material
            if material_name:
                f.write(f"usemtl {material_name}\n")
            
            # Faces (1-indexed in OBJ)
            f.write("# Faces\n")
            if normals is not None and len(normals) > 0:
                # With normals: f v1//vn1 v2//vn2 v3//vn3
                for tri in triangles:
                    f.write(
                        f"f {tri[0]+1}//{tri[0]+1} "
                        f"{tri[1]+1}//{tri[1]+1} "
                        f"{tri[2]+1}//{tri[2]+1}\n"
                    )
            else:
                # Without normals: f v1 v2 v3
                for tri in triangles:
                    f.write(f"f {tri[0]+1} {tri[1]+1} {tri[2]+1}\n")
    
    def _write_mtl_file(
        self,
        path: Path,
        material_name: str,
        colors: np.ndarray,
    ) -> None:
        """
        Write MTL material file.
        
        For vertex colors, we create a simple diffuse material.
        The average color is used as the material color since OBJ
        doesn't directly support per-vertex colors.
        """
        with open(path, 'w') as f:
            f.write("# MTL file exported by NeoScanner\n\n")
            
            # Calculate average color for material
            avg_color = np.mean(colors, axis=0) if len(colors) > 0 else np.array([0.8, 0.8, 0.8])
            
            f.write(f"newmtl {material_name}\n")
            f.write("illum 2\n")  # Diffuse + specular
            f.write(f"Kd {avg_color[0]:.4f} {avg_color[1]:.4f} {avg_color[2]:.4f}\n")  # Diffuse
            f.write("Ks 0.1 0.1 0.1\n")  # Specular (low)
            f.write("Ka 0.1 0.1 0.1\n")  # Ambient
            f.write("Ns 32.0\n")  # Shininess
            f.write("d 1.0\n")  # Opacity

"""
GLB/GLTF exporter.

Exports meshes in GLB (binary GLTF) format for web and AR/VR.
Uses trimesh for reliable GLTF generation.
"""

import logging
from pathlib import Path
from typing import Optional

import numpy as np
import open3d as o3d

from .base import Exporter, ExportFormat, ExportOptions, ExportResult

logger = logging.getLogger(__name__)

# Check for trimesh availability
try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    TRIMESH_AVAILABLE = False
    logger.warning("trimesh not installed, GLB export will be limited")


class GLBExporter(Exporter):
    """
    GLB/GLTF mesh exporter for web and AR/VR.
    
    Features:
    - Binary GLB format (single file)
    - GLTF format (separate files, optional)
    - Vertex colors support
    - Y-up coordinate system (standard for web)
    - Compatible with Three.js, Babylon.js, AR viewers
    
    GLB is ideal for:
    - Web 3D viewers (Three.js, Babylon.js)
    - AR/VR applications
    - Mobile viewing
    - Single-file distribution
    
    Requires: trimesh library
    
    Usage:
        exporter = GLBExporter()
        result = exporter.export_mesh(
            mesh,
            Path("model.glb"),
            ExportOptions(center_origin=True)
        )
    """
    
    @property
    def format(self) -> ExportFormat:
        return ExportFormat.GLB
    
    @property
    def format_name(self) -> str:
        return "GLB (Binary GLTF)"
    
    @property
    def file_extension(self) -> str:
        return "glb"
    
    @property
    def supports_mesh(self) -> bool:
        return True
    
    @property
    def supports_point_cloud(self) -> bool:
        return False  # GLTF doesn't natively support point clouds
    
    @property
    def supports_vertex_colors(self) -> bool:
        return True
    
    @property
    def supports_textures(self) -> bool:
        return True
    
    @classmethod
    def is_available(cls) -> bool:
        """Check if GLB export is available (trimesh installed)."""
        return TRIMESH_AVAILABLE
    
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        output_path: Path,
        options: Optional[ExportOptions] = None,
    ) -> ExportResult:
        """
        Export mesh to GLB format.
        
        Args:
            mesh: Open3D TriangleMesh
            output_path: Output file path
            options: Export options
            
        Returns:
            ExportResult with success status
        """
        if not TRIMESH_AVAILABLE:
            return ExportResult(
                success=False,
                error_message="trimesh library not installed. Install with: pip install trimesh",
            )
        
        options = options or ExportOptions()
        output_path = Path(output_path)
        
        # Determine output format
        use_glb = not options.gltf_separate_files
        extension = ".glb" if use_glb else ".gltf"
        
        if output_path.suffix.lower() not in [".glb", ".gltf"]:
            output_path = output_path.with_suffix(extension)
        
        # Create output directory
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        try:
            # Prepare mesh
            processed = self._prepare_mesh(mesh, options)
            
            # Convert to trimesh
            trimesh_mesh = self._open3d_to_trimesh(processed, options)
            
            if trimesh_mesh is None:
                return ExportResult(
                    success=False,
                    error_message="Failed to convert mesh to trimesh format",
                )
            
            # Export using trimesh
            if use_glb:
                # Export as binary GLB
                trimesh_mesh.export(str(output_path), file_type='glb')
            else:
                # Export as GLTF with separate files
                trimesh_mesh.export(str(output_path), file_type='gltf')
            
            file_size = self._get_file_size(output_path)
            
            logger.info(
                f"Exported {'GLB' if use_glb else 'GLTF'}: "
                f"{len(trimesh_mesh.vertices)} vertices, "
                f"{len(trimesh_mesh.faces)} triangles, "
                f"{file_size / 1024:.1f} KB"
            )
            
            return ExportResult(
                success=True,
                output_path=output_path,
                vertex_count=len(trimesh_mesh.vertices),
                face_count=len(trimesh_mesh.faces),
                file_size_bytes=file_size,
            )
            
        except Exception as e:
            logger.error(f"GLB export failed: {e}", exc_info=True)
            return ExportResult(
                success=False,
                error_message=str(e),
            )
    
    def _open3d_to_trimesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        options: ExportOptions,
    ) -> Optional["trimesh.Trimesh"]:
        """
        Convert Open3D mesh to trimesh.
        
        Args:
            mesh: Open3D TriangleMesh
            options: Export options
            
        Returns:
            trimesh.Trimesh or None on failure
        """
        vertices = np.asarray(mesh.vertices)
        faces = np.asarray(mesh.triangles)
        
        if len(vertices) == 0 or len(faces) == 0:
            return None
        
        # Get vertex colors if available
        vertex_colors = None
        if options.include_vertex_colors and mesh.has_vertex_colors():
            colors = np.asarray(mesh.vertex_colors)
            # Convert to RGBA (0-255)
            vertex_colors = np.hstack([
                (colors * 255).astype(np.uint8),
                np.full((len(colors), 1), 255, dtype=np.uint8)  # Alpha
            ])
        
        # Get vertex normals if available
        vertex_normals = None
        if options.include_normals and mesh.has_vertex_normals():
            vertex_normals = np.asarray(mesh.vertex_normals)
        
        # Create trimesh object
        tm = trimesh.Trimesh(
            vertices=vertices,
            faces=faces,
            vertex_normals=vertex_normals,
            vertex_colors=vertex_colors,
        )
        
        return tm

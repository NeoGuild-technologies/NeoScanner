"""
3D model export functionality.

Supports multiple export formats: GLB, GLTF, PLY, OBJ, STL.
"""

from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Optional, List
import numpy as np
from loguru import logger

try:
    import open3d as o3d
    OPEN3D_AVAILABLE = True
except ImportError:
    OPEN3D_AVAILABLE = False

try:
    import trimesh
    TRIMESH_AVAILABLE = True
except ImportError:
    TRIMESH_AVAILABLE = False


class ExportFormat(str, Enum):
    """Supported export formats."""
    GLB = "glb"  # Binary glTF (recommended)
    GLTF = "gltf"  # JSON glTF with separate binary
    PLY = "ply"  # Stanford PLY
    OBJ = "obj"  # Wavefront OBJ
    STL = "stl"  # STL for 3D printing
    FBX = "fbx"  # Autodesk FBX (limited support)


@dataclass
class ExportOptions:
    """Options for mesh export."""
    format: ExportFormat = ExportFormat.GLB
    include_textures: bool = True
    include_normals: bool = True
    include_vertex_colors: bool = True
    simplify_for_web: bool = False
    web_target_faces: int = 50000
    binary: bool = True  # For PLY and GLTF


@dataclass
class ExportResult:
    """Result of export operation."""
    success: bool
    output_path: Optional[Path] = None
    error_message: Optional[str] = None
    file_size_bytes: int = 0
    vertex_count: int = 0
    face_count: int = 0


def get_format_extension(format: ExportFormat) -> str:
    """Get file extension for format."""
    return f".{format.value}"


def export_mesh(
    mesh_path: Path,
    output_path: Path,
    options: Optional[ExportOptions] = None,
) -> ExportResult:
    """
    Export mesh to specified format.
    
    Args:
        mesh_path: Path to input mesh
        output_path: Path for output file
        options: Export options
        
    Returns:
        ExportResult with status and details
    """
    if options is None:
        options = ExportOptions()
    
    # Determine format from output path if not specified
    suffix = output_path.suffix.lower().lstrip(".")
    try:
        format = ExportFormat(suffix)
    except ValueError:
        format = options.format
    
    if not OPEN3D_AVAILABLE and not TRIMESH_AVAILABLE:
        return ExportResult(
            success=False,
            error_message="Neither Open3D nor trimesh available for export"
        )
    
    try:
        # Load mesh
        if OPEN3D_AVAILABLE:
            mesh = o3d.io.read_triangle_mesh(str(mesh_path))
            if len(mesh.vertices) == 0:
                return ExportResult(
                    success=False,
                    error_message=f"Failed to load mesh from {mesh_path}"
                )
            
            vertex_count = len(mesh.vertices)
            face_count = len(mesh.triangles)
            
            # Simplify for web if requested
            if options.simplify_for_web and face_count > options.web_target_faces:
                mesh = mesh.simplify_quadric_decimation(options.web_target_faces)
                face_count = len(mesh.triangles)
                vertex_count = len(mesh.vertices)
            
            # Ensure normals
            if options.include_normals and not mesh.has_vertex_normals():
                mesh.compute_vertex_normals()
            
            # Export based on format
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            if format in (ExportFormat.GLB, ExportFormat.GLTF):
                # Use trimesh for better glTF support
                if TRIMESH_AVAILABLE:
                    return _export_gltf_trimesh(mesh, output_path, options)
                else:
                    # Fallback to Open3D
                    success = o3d.io.write_triangle_mesh(
                        str(output_path), mesh,
                        write_vertex_normals=options.include_normals,
                        write_vertex_colors=options.include_vertex_colors,
                    )
            else:
                # PLY, OBJ, STL
                success = o3d.io.write_triangle_mesh(
                    str(output_path), mesh,
                    write_vertex_normals=options.include_normals,
                    write_vertex_colors=options.include_vertex_colors,
                    write_ascii=not options.binary,
                )
            
            if success and output_path.exists():
                return ExportResult(
                    success=True,
                    output_path=output_path,
                    file_size_bytes=output_path.stat().st_size,
                    vertex_count=vertex_count,
                    face_count=face_count,
                )
            else:
                return ExportResult(
                    success=False,
                    error_message="Export failed"
                )
        
        elif TRIMESH_AVAILABLE:
            return _export_trimesh(mesh_path, output_path, options)
        
    except Exception as e:
        logger.error(f"Export failed: {e}")
        return ExportResult(
            success=False,
            error_message=str(e)
        )


def _export_gltf_trimesh(
    o3d_mesh: "o3d.geometry.TriangleMesh",
    output_path: Path,
    options: ExportOptions,
) -> ExportResult:
    """Export to glTF using trimesh."""
    try:
        # Convert Open3D mesh to trimesh
        vertices = np.asarray(o3d_mesh.vertices)
        faces = np.asarray(o3d_mesh.triangles)
        
        tm = trimesh.Trimesh(vertices=vertices, faces=faces)
        
        # Add vertex colors if present
        if options.include_vertex_colors and o3d_mesh.has_vertex_colors():
            colors = np.asarray(o3d_mesh.vertex_colors)
            # Convert to 0-255 range with alpha
            colors_rgba = np.column_stack([
                (colors * 255).astype(np.uint8),
                np.full(len(colors), 255, dtype=np.uint8)
            ])
            tm.visual = trimesh.visual.ColorVisuals(
                vertex_colors=colors_rgba
            )
        
        # Add normals
        if options.include_normals and o3d_mesh.has_vertex_normals():
            tm.vertex_normals = np.asarray(o3d_mesh.vertex_normals)
        
        # Export
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tm.export(str(output_path))
        
        if output_path.exists():
            return ExportResult(
                success=True,
                output_path=output_path,
                file_size_bytes=output_path.stat().st_size,
                vertex_count=len(vertices),
                face_count=len(faces),
            )
        else:
            return ExportResult(
                success=False,
                error_message="Export file not created"
            )
        
    except Exception as e:
        logger.error(f"Trimesh glTF export failed: {e}")
        return ExportResult(
            success=False,
            error_message=str(e)
        )


def _export_trimesh(
    mesh_path: Path,
    output_path: Path,
    options: ExportOptions,
) -> ExportResult:
    """Export using trimesh directly."""
    try:
        tm = trimesh.load(str(mesh_path))
        
        if options.simplify_for_web:
            # Trimesh simplification
            if hasattr(tm, 'simplify_quadric_decimation'):
                tm = tm.simplify_quadric_decimation(options.web_target_faces)
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        tm.export(str(output_path))
        
        if output_path.exists():
            return ExportResult(
                success=True,
                output_path=output_path,
                file_size_bytes=output_path.stat().st_size,
                vertex_count=len(tm.vertices),
                face_count=len(tm.faces),
            )
        else:
            return ExportResult(
                success=False,
                error_message="Export file not created"
            )
        
    except Exception as e:
        logger.error(f"Trimesh export failed: {e}")
        return ExportResult(
            success=False,
            error_message=str(e)
        )


def export_pointcloud(
    pcd_path: Path,
    output_path: Path,
    binary: bool = True,
) -> ExportResult:
    """Export point cloud to PLY format."""
    if not OPEN3D_AVAILABLE:
        return ExportResult(
            success=False,
            error_message="Open3D not available"
        )
    
    try:
        pcd = o3d.io.read_point_cloud(str(pcd_path))
        if len(pcd.points) == 0:
            return ExportResult(
                success=False,
                error_message=f"Failed to load point cloud from {pcd_path}"
            )
        
        output_path.parent.mkdir(parents=True, exist_ok=True)
        success = o3d.io.write_point_cloud(
            str(output_path), pcd,
            write_ascii=not binary,
        )
        
        if success and output_path.exists():
            return ExportResult(
                success=True,
                output_path=output_path,
                file_size_bytes=output_path.stat().st_size,
                vertex_count=len(pcd.points),
            )
        else:
            return ExportResult(
                success=False,
                error_message="Point cloud export failed"
            )
        
    except Exception as e:
        logger.error(f"Point cloud export failed: {e}")
        return ExportResult(
            success=False,
            error_message=str(e)
        )


def batch_export(
    mesh_path: Path,
    output_dir: Path,
    formats: List[ExportFormat],
    base_name: str = "model",
    options: Optional[ExportOptions] = None,
) -> dict[ExportFormat, ExportResult]:
    """
    Export mesh to multiple formats.
    
    Args:
        mesh_path: Input mesh path
        output_dir: Output directory
        formats: List of formats to export
        base_name: Base filename (without extension)
        options: Export options
        
    Returns:
        Dict mapping format to ExportResult
    """
    results = {}
    
    for fmt in formats:
        output_path = output_dir / f"{base_name}{get_format_extension(fmt)}"
        
        if options:
            opts = ExportOptions(**options.__dict__)
            opts.format = fmt
        else:
            opts = ExportOptions(format=fmt)
        
        results[fmt] = export_mesh(mesh_path, output_path, opts)
        
        if results[fmt].success:
            logger.info(f"Exported {fmt.value}: {output_path}")
        else:
            logger.warning(f"Failed to export {fmt.value}: {results[fmt].error_message}")
    
    return results

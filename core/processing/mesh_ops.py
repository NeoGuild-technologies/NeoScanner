"""
Mesh processing operations.

Utilities for mesh cleaning, simplification, and manipulation.
"""

from pathlib import Path
from typing import Optional, Tuple
import numpy as np
from numpy.typing import NDArray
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


def load_mesh(path: Path) -> Optional["o3d.geometry.TriangleMesh"]:
    """Load mesh from file."""
    if not OPEN3D_AVAILABLE:
        logger.error("Open3D not available")
        return None
    
    try:
        mesh = o3d.io.read_triangle_mesh(str(path))
        if len(mesh.vertices) == 0:
            logger.error(f"Empty mesh loaded from {path}")
            return None
        return mesh
    except Exception as e:
        logger.error(f"Failed to load mesh from {path}: {e}")
        return None


def save_mesh(mesh: "o3d.geometry.TriangleMesh", path: Path) -> bool:
    """Save mesh to file."""
    if not OPEN3D_AVAILABLE:
        logger.error("Open3D not available")
        return False
    
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        o3d.io.write_triangle_mesh(str(path), mesh)
        logger.info(f"Saved mesh to {path}")
        return True
    except Exception as e:
        logger.error(f"Failed to save mesh to {path}: {e}")
        return False


def simplify_mesh(
    mesh: "o3d.geometry.TriangleMesh",
    target_faces: int,
    method: str = "quadric",
) -> "o3d.geometry.TriangleMesh":
    """
    Simplify mesh to target face count.
    
    Args:
        mesh: Input mesh
        target_faces: Target number of faces
        method: 'quadric' or 'vertex_clustering'
        
    Returns:
        Simplified mesh
    """
    if not OPEN3D_AVAILABLE:
        return mesh
    
    current_faces = len(mesh.triangles)
    if current_faces <= target_faces:
        return mesh
    
    logger.info(f"Simplifying mesh from {current_faces} to {target_faces} faces")
    
    if method == "quadric":
        simplified = mesh.simplify_quadric_decimation(target_faces)
    else:
        # Vertex clustering
        voxel_size = mesh.get_axis_aligned_bounding_box().get_extent().max() / 100
        simplified = mesh.simplify_vertex_clustering(voxel_size)
    
    logger.info(f"Simplified to {len(simplified.triangles)} faces")
    return simplified


def clean_mesh(
    mesh: "o3d.geometry.TriangleMesh",
    remove_degenerate: bool = True,
    remove_duplicated_vertices: bool = True,
    remove_duplicated_triangles: bool = True,
    remove_unreferenced_vertices: bool = True,
) -> "o3d.geometry.TriangleMesh":
    """
    Clean mesh by removing degenerate/duplicate elements.
    
    Args:
        mesh: Input mesh
        remove_degenerate: Remove degenerate triangles
        remove_duplicated_vertices: Remove duplicate vertices
        remove_duplicated_triangles: Remove duplicate triangles
        remove_unreferenced_vertices: Remove unreferenced vertices
        
    Returns:
        Cleaned mesh
    """
    if not OPEN3D_AVAILABLE:
        return mesh
    
    if remove_degenerate:
        mesh.remove_degenerate_triangles()
    
    if remove_duplicated_vertices:
        mesh.remove_duplicated_vertices()
    
    if remove_duplicated_triangles:
        mesh.remove_duplicated_triangles()
    
    if remove_unreferenced_vertices:
        mesh.remove_unreferenced_vertices()
    
    return mesh


def compute_mesh_normals(
    mesh: "o3d.geometry.TriangleMesh",
    normalize: bool = True,
) -> "o3d.geometry.TriangleMesh":
    """Compute vertex and triangle normals."""
    if not OPEN3D_AVAILABLE:
        return mesh
    
    mesh.compute_vertex_normals()
    mesh.compute_triangle_normals()
    
    if normalize:
        mesh.normalize_normals()
    
    return mesh


def smooth_mesh(
    mesh: "o3d.geometry.TriangleMesh",
    iterations: int = 1,
    method: str = "laplacian",
) -> "o3d.geometry.TriangleMesh":
    """
    Smooth mesh surface.
    
    Args:
        mesh: Input mesh
        iterations: Number of smoothing iterations
        method: 'laplacian' or 'taubin'
        
    Returns:
        Smoothed mesh
    """
    if not OPEN3D_AVAILABLE:
        return mesh
    
    if method == "laplacian":
        smoothed = mesh.filter_smooth_laplacian(
            number_of_iterations=iterations
        )
    else:  # taubin
        smoothed = mesh.filter_smooth_taubin(
            number_of_iterations=iterations
        )
    
    return smoothed


def fill_holes(
    mesh: "o3d.geometry.TriangleMesh",
    hole_size: float = 0.0,
) -> "o3d.geometry.TriangleMesh":
    """
    Fill holes in mesh.
    
    Note: Open3D has limited hole filling. For better results, use trimesh.
    """
    if TRIMESH_AVAILABLE:
        try:
            # Convert to trimesh
            tm = trimesh.Trimesh(
                vertices=np.asarray(mesh.vertices),
                faces=np.asarray(mesh.triangles),
            )
            
            # Fill holes
            trimesh.repair.fill_holes(tm)
            
            # Convert back
            mesh.vertices = o3d.utility.Vector3dVector(tm.vertices)
            mesh.triangles = o3d.utility.Vector3iVector(tm.faces)
            
            return mesh
        except Exception as e:
            logger.warning(f"Hole filling failed: {e}")
    
    return mesh


def get_mesh_stats(mesh: "o3d.geometry.TriangleMesh") -> dict:
    """Get mesh statistics."""
    if not OPEN3D_AVAILABLE:
        return {}
    
    bounds = mesh.get_axis_aligned_bounding_box()
    extent = bounds.get_extent()
    
    return {
        "vertices": len(mesh.vertices),
        "triangles": len(mesh.triangles),
        "has_vertex_normals": mesh.has_vertex_normals(),
        "has_vertex_colors": mesh.has_vertex_colors(),
        "has_triangle_normals": mesh.has_triangle_normals(),
        "bounds_min": np.asarray(bounds.min_bound).tolist(),
        "bounds_max": np.asarray(bounds.max_bound).tolist(),
        "extent": extent.tolist(),
        "is_watertight": mesh.is_watertight(),
        "is_orientable": mesh.is_orientable(),
        "surface_area": mesh.get_surface_area(),
    }


def center_mesh(mesh: "o3d.geometry.TriangleMesh") -> "o3d.geometry.TriangleMesh":
    """Center mesh at origin."""
    if not OPEN3D_AVAILABLE:
        return mesh
    
    center = mesh.get_center()
    mesh.translate(-center)
    return mesh


def scale_mesh(
    mesh: "o3d.geometry.TriangleMesh",
    scale: float,
) -> "o3d.geometry.TriangleMesh":
    """Scale mesh uniformly."""
    if not OPEN3D_AVAILABLE:
        return mesh
    
    mesh.scale(scale, center=mesh.get_center())
    return mesh


def normalize_mesh_size(
    mesh: "o3d.geometry.TriangleMesh",
    target_size: float = 1.0,
) -> "o3d.geometry.TriangleMesh":
    """Normalize mesh to fit in target_size bounding box."""
    if not OPEN3D_AVAILABLE:
        return mesh
    
    bounds = mesh.get_axis_aligned_bounding_box()
    current_size = bounds.get_extent().max()
    
    if current_size > 0:
        scale_factor = target_size / current_size
        mesh = center_mesh(mesh)
        mesh = scale_mesh(mesh, scale_factor)
    
    return mesh

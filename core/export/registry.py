"""
Export format registry.

Provides a unified interface for getting exporters by format
and convenient export helper functions.
"""

import logging
from pathlib import Path
from typing import Dict, List, Optional, Type, Union

import open3d as o3d

from .base import Exporter, ExportFormat, ExportOptions, ExportResult
from .stl import STLExporter
from .ply import PLYExporter
from .obj import OBJExporter
from .glb import GLBExporter

logger = logging.getLogger(__name__)


class ExportRegistry:
    """
    Registry of available export formats.
    
    Provides methods to:
    - Get exporter by format or file extension
    - List available formats
    - Check format capabilities
    
    Usage:
        # Get exporter by format
        exporter = ExportRegistry.get_exporter(ExportFormat.STL)
        
        # Get exporter by extension
        exporter = ExportRegistry.get_exporter_for_extension("glb")
        
        # List formats supporting mesh export
        formats = ExportRegistry.get_mesh_formats()
    """
    
    # Map format to exporter class
    _exporters: Dict[ExportFormat, Type[Exporter]] = {
        ExportFormat.STL: STLExporter,
        ExportFormat.PLY: PLYExporter,
        ExportFormat.OBJ: OBJExporter,
        ExportFormat.GLB: GLBExporter,
        ExportFormat.GLTF: GLBExporter,  # Same exporter handles both
    }
    
    # Map file extension to format
    _extension_map: Dict[str, ExportFormat] = {
        "stl": ExportFormat.STL,
        "ply": ExportFormat.PLY,
        "obj": ExportFormat.OBJ,
        "glb": ExportFormat.GLB,
        "gltf": ExportFormat.GLTF,
    }
    
    @classmethod
    def get_exporter(cls, format: Union[ExportFormat, str]) -> Optional[Exporter]:
        """
        Get exporter instance for a format.
        
        Args:
            format: ExportFormat enum or format string (e.g., "stl", "ply")
            
        Returns:
            Exporter instance or None if not found
        """
        # Convert string to enum if needed
        if isinstance(format, str):
            try:
                format = ExportFormat(format.lower())
            except ValueError:
                # Try extension lookup
                format = cls._extension_map.get(format.lower())
                if format is None:
                    return None
        
        exporter_class = cls._exporters.get(format)
        if exporter_class is None:
            return None
        
        return exporter_class()
    
    @classmethod
    def get_exporter_for_extension(cls, extension: str) -> Optional[Exporter]:
        """
        Get exporter for a file extension.
        
        Args:
            extension: File extension (with or without dot)
            
        Returns:
            Exporter instance or None if not found
        """
        ext = extension.lstrip(".").lower()
        format = cls._extension_map.get(ext)
        
        if format is None:
            return None
        
        return cls.get_exporter(format)
    
    @classmethod
    def get_exporter_for_path(cls, path: Union[str, Path]) -> Optional[Exporter]:
        """
        Get exporter based on file path extension.
        
        Args:
            path: File path
            
        Returns:
            Exporter instance or None if extension not recognized
        """
        path = Path(path)
        return cls.get_exporter_for_extension(path.suffix)
    
    @classmethod
    def get_available_formats(cls) -> List[ExportFormat]:
        """Get list of all available export formats."""
        return list(cls._exporters.keys())
    
    @classmethod
    def get_mesh_formats(cls) -> List[ExportFormat]:
        """Get formats that support mesh export."""
        return [
            fmt for fmt, exp_cls in cls._exporters.items()
            if exp_cls().supports_mesh
        ]
    
    @classmethod
    def get_point_cloud_formats(cls) -> List[ExportFormat]:
        """Get formats that support point cloud export."""
        return [
            fmt for fmt, exp_cls in cls._exporters.items()
            if exp_cls().supports_point_cloud
        ]
    
    @classmethod
    def get_format_info(cls, format: ExportFormat) -> Dict:
        """
        Get information about a format.
        
        Returns:
            Dict with format capabilities
        """
        exporter = cls.get_exporter(format)
        if exporter is None:
            return {}
        
        return {
            "format": format.value,
            "name": exporter.format_name,
            "extension": exporter.file_extension,
            "supports_mesh": exporter.supports_mesh,
            "supports_point_cloud": exporter.supports_point_cloud,
            "supports_vertex_colors": exporter.supports_vertex_colors,
            "supports_textures": exporter.supports_textures,
        }
    
    @classmethod
    def get_all_format_info(cls) -> List[Dict]:
        """Get information about all formats."""
        return [
            cls.get_format_info(fmt)
            for fmt in cls.get_available_formats()
        ]


# Convenience functions

def get_exporter(format: Union[ExportFormat, str]) -> Optional[Exporter]:
    """
    Get exporter for a format.
    
    Args:
        format: ExportFormat enum or string
        
    Returns:
        Exporter instance or None
    """
    return ExportRegistry.get_exporter(format)


def export_mesh(
    mesh: o3d.geometry.TriangleMesh,
    output_path: Union[str, Path],
    format: Optional[Union[ExportFormat, str]] = None,
    options: Optional[ExportOptions] = None,
) -> ExportResult:
    """
    Export mesh to file.
    
    Format is auto-detected from file extension if not specified.
    
    Args:
        mesh: Open3D TriangleMesh
        output_path: Output file path
        format: Export format (auto-detect if None)
        options: Export options
        
    Returns:
        ExportResult with success status
    """
    output_path = Path(output_path)
    
    # Get exporter
    if format is not None:
        exporter = ExportRegistry.get_exporter(format)
    else:
        exporter = ExportRegistry.get_exporter_for_path(output_path)
    
    if exporter is None:
        return ExportResult(
            success=False,
            error_message=f"No exporter found for format/extension: {format or output_path.suffix}",
        )
    
    if not exporter.supports_mesh:
        return ExportResult(
            success=False,
            error_message=f"{exporter.format_name} does not support mesh export",
        )
    
    return exporter.export_mesh(mesh, output_path, options)


def export_point_cloud(
    point_cloud: o3d.geometry.PointCloud,
    output_path: Union[str, Path],
    format: Optional[Union[ExportFormat, str]] = None,
    options: Optional[ExportOptions] = None,
) -> ExportResult:
    """
    Export point cloud to file.
    
    Format is auto-detected from file extension if not specified.
    
    Args:
        point_cloud: Open3D PointCloud
        output_path: Output file path
        format: Export format (auto-detect if None)
        options: Export options
        
    Returns:
        ExportResult with success status
    """
    output_path = Path(output_path)
    
    # Get exporter
    if format is not None:
        exporter = ExportRegistry.get_exporter(format)
    else:
        exporter = ExportRegistry.get_exporter_for_path(output_path)
    
    if exporter is None:
        return ExportResult(
            success=False,
            error_message=f"No exporter found for format/extension: {format or output_path.suffix}",
        )
    
    if not exporter.supports_point_cloud:
        return ExportResult(
            success=False,
            error_message=f"{exporter.format_name} does not support point cloud export",
        )
    
    return exporter.export_point_cloud(point_cloud, output_path, options)

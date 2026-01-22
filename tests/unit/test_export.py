"""
Unit tests for export module.
"""

import pytest
import numpy as np
import tempfile
from pathlib import Path

import open3d as o3d

from core.export import (
    ExportFormat,
    ExportOptions,
    ExportResult,
    ExportRegistry,
    STLExporter,
    PLYExporter,
    OBJExporter,
    GLBExporter,
    get_exporter,
    export_mesh,
    export_point_cloud,
)


# -----------------------------------------------------------------------------
# Fixtures
# -----------------------------------------------------------------------------


@pytest.fixture
def sample_mesh():
    """Create a simple triangle mesh (cube)."""
    mesh = o3d.geometry.TriangleMesh.create_box(width=1.0, height=1.0, depth=1.0)
    mesh.compute_vertex_normals()
    # Add colors
    mesh.vertex_colors = o3d.utility.Vector3dVector(
        np.random.rand(len(mesh.vertices), 3)
    )
    return mesh


@pytest.fixture
def sample_point_cloud():
    """Create a simple point cloud."""
    points = np.random.rand(1000, 3)
    colors = np.random.rand(1000, 3)
    
    pcd = o3d.geometry.PointCloud()
    pcd.points = o3d.utility.Vector3dVector(points)
    pcd.colors = o3d.utility.Vector3dVector(colors)
    pcd.estimate_normals()
    
    return pcd


@pytest.fixture
def temp_dir():
    """Create a temporary directory for test outputs."""
    with tempfile.TemporaryDirectory() as tmpdir:
        yield Path(tmpdir)


# -----------------------------------------------------------------------------
# ExportFormat Tests
# -----------------------------------------------------------------------------


class TestExportFormat:
    """Tests for ExportFormat enum."""
    
    def test_format_values(self):
        """Test that format values are strings."""
        assert ExportFormat.STL.value == "stl"
        assert ExportFormat.PLY.value == "ply"
        assert ExportFormat.OBJ.value == "obj"
        assert ExportFormat.GLB.value == "glb"
    
    def test_format_from_string(self):
        """Test creating format from string."""
        assert ExportFormat("stl") == ExportFormat.STL
        assert ExportFormat("ply") == ExportFormat.PLY


# -----------------------------------------------------------------------------
# ExportOptions Tests
# -----------------------------------------------------------------------------


class TestExportOptions:
    """Tests for ExportOptions dataclass."""
    
    def test_default_options(self):
        """Test default option values."""
        opts = ExportOptions()
        
        assert opts.up_axis == "Y"
        assert opts.scale == 1.0
        assert opts.center_origin is False
        assert opts.binary is True
        assert opts.include_vertex_colors is True
    
    def test_for_3d_printing(self):
        """Test 3D printing preset."""
        opts = ExportOptions().for_3d_printing()
        
        assert opts.up_axis == "Z"
        assert opts.scale == 1000.0  # Millimeters
        assert opts.center_origin is True
    
    def test_for_web(self):
        """Test web preset."""
        opts = ExportOptions().for_web()
        
        assert opts.up_axis == "Y"
        assert opts.simplify is True
        assert opts.center_origin is True


# -----------------------------------------------------------------------------
# ExportResult Tests
# -----------------------------------------------------------------------------


class TestExportResult:
    """Tests for ExportResult dataclass."""
    
    def test_successful_result(self):
        """Test successful export result."""
        result = ExportResult(
            success=True,
            output_path=Path("/tmp/test.stl"),
            vertex_count=100,
            face_count=50,
            file_size_bytes=1024,
        )
        
        assert result.success is True
        assert result.file_size_mb == pytest.approx(0.0009765625, rel=0.01)
    
    def test_failed_result(self):
        """Test failed export result."""
        result = ExportResult(
            success=False,
            error_message="Test error",
        )
        
        assert result.success is False
        assert result.error_message == "Test error"


# -----------------------------------------------------------------------------
# ExportRegistry Tests
# -----------------------------------------------------------------------------


class TestExportRegistry:
    """Tests for ExportRegistry class."""
    
    def test_get_exporter_by_format(self):
        """Test getting exporter by format enum."""
        exporter = ExportRegistry.get_exporter(ExportFormat.STL)
        assert isinstance(exporter, STLExporter)
        
        exporter = ExportRegistry.get_exporter(ExportFormat.PLY)
        assert isinstance(exporter, PLYExporter)
    
    def test_get_exporter_by_string(self):
        """Test getting exporter by string."""
        exporter = ExportRegistry.get_exporter("stl")
        assert isinstance(exporter, STLExporter)
        
        exporter = ExportRegistry.get_exporter("ply")
        assert isinstance(exporter, PLYExporter)
    
    def test_get_exporter_for_extension(self):
        """Test getting exporter by file extension."""
        exporter = ExportRegistry.get_exporter_for_extension(".stl")
        assert isinstance(exporter, STLExporter)
        
        exporter = ExportRegistry.get_exporter_for_extension("ply")
        assert isinstance(exporter, PLYExporter)
    
    def test_get_exporter_for_path(self):
        """Test getting exporter by file path."""
        exporter = ExportRegistry.get_exporter_for_path("/tmp/model.stl")
        assert isinstance(exporter, STLExporter)
        
        exporter = ExportRegistry.get_exporter_for_path(Path("output.obj"))
        assert isinstance(exporter, OBJExporter)
    
    def test_get_mesh_formats(self):
        """Test listing mesh formats."""
        formats = ExportRegistry.get_mesh_formats()
        
        assert ExportFormat.STL in formats
        assert ExportFormat.PLY in formats
        assert ExportFormat.OBJ in formats
    
    def test_get_point_cloud_formats(self):
        """Test listing point cloud formats."""
        formats = ExportRegistry.get_point_cloud_formats()
        
        assert ExportFormat.PLY in formats
        assert ExportFormat.STL not in formats  # STL doesn't support point clouds
    
    def test_get_format_info(self):
        """Test getting format info."""
        info = ExportRegistry.get_format_info(ExportFormat.PLY)
        
        assert info["format"] == "ply"
        assert info["supports_mesh"] is True
        assert info["supports_point_cloud"] is True
        assert info["supports_vertex_colors"] is True
    
    def test_unknown_format(self):
        """Test that unknown format returns None."""
        exporter = ExportRegistry.get_exporter("unknown")
        assert exporter is None


# -----------------------------------------------------------------------------
# STL Exporter Tests
# -----------------------------------------------------------------------------


class TestSTLExporter:
    """Tests for STL exporter."""
    
    def test_properties(self):
        """Test exporter properties."""
        exporter = STLExporter()
        
        assert exporter.format == ExportFormat.STL
        assert exporter.file_extension == "stl"
        assert exporter.supports_mesh is True
        assert exporter.supports_point_cloud is False
        assert exporter.supports_vertex_colors is False
    
    def test_export_binary(self, sample_mesh, temp_dir):
        """Test binary STL export."""
        exporter = STLExporter()
        output_path = temp_dir / "test.stl"
        
        result = exporter.export_mesh(
            sample_mesh,
            output_path,
            ExportOptions(binary=True),
        )
        
        assert result.success is True
        assert result.output_path.exists()
        assert result.face_count > 0
        assert result.file_size_bytes > 0
    
    def test_export_ascii(self, sample_mesh, temp_dir):
        """Test ASCII STL export."""
        exporter = STLExporter()
        output_path = temp_dir / "test_ascii.stl"
        
        result = exporter.export_mesh(
            sample_mesh,
            output_path,
            ExportOptions(stl_ascii=True),
        )
        
        assert result.success is True
        assert result.output_path.exists()
        
        # ASCII STL should start with "solid"
        with open(result.output_path, 'r') as f:
            first_line = f.readline()
            assert first_line.startswith("solid")
    
    def test_export_with_scale(self, sample_mesh, temp_dir):
        """Test STL export with scale transformation."""
        exporter = STLExporter()
        output_path = temp_dir / "test_scaled.stl"
        
        result = exporter.export_mesh(
            sample_mesh,
            output_path,
            ExportOptions(scale=1000.0),  # Convert to mm
        )
        
        assert result.success is True


# -----------------------------------------------------------------------------
# PLY Exporter Tests
# -----------------------------------------------------------------------------


class TestPLYExporter:
    """Tests for PLY exporter."""
    
    def test_properties(self):
        """Test exporter properties."""
        exporter = PLYExporter()
        
        assert exporter.format == ExportFormat.PLY
        assert exporter.file_extension == "ply"
        assert exporter.supports_mesh is True
        assert exporter.supports_point_cloud is True
        assert exporter.supports_vertex_colors is True
    
    def test_export_mesh(self, sample_mesh, temp_dir):
        """Test PLY mesh export."""
        exporter = PLYExporter()
        output_path = temp_dir / "test.ply"
        
        result = exporter.export_mesh(sample_mesh, output_path)
        
        assert result.success is True
        assert result.output_path.exists()
        assert result.vertex_count > 0
        assert result.face_count > 0
    
    def test_export_point_cloud(self, sample_point_cloud, temp_dir):
        """Test PLY point cloud export."""
        exporter = PLYExporter()
        output_path = temp_dir / "points.ply"
        
        result = exporter.export_point_cloud(sample_point_cloud, output_path)
        
        assert result.success is True
        assert result.output_path.exists()
        assert result.point_count > 0
    
    def test_export_ascii(self, sample_mesh, temp_dir):
        """Test ASCII PLY export."""
        exporter = PLYExporter()
        output_path = temp_dir / "test_ascii.ply"
        
        result = exporter.export_mesh(
            sample_mesh,
            output_path,
            ExportOptions(binary=False),
        )
        
        assert result.success is True
        
        # ASCII PLY should have readable header
        with open(result.output_path, 'r') as f:
            first_line = f.readline()
            assert "ply" in first_line.lower()


# -----------------------------------------------------------------------------
# OBJ Exporter Tests
# -----------------------------------------------------------------------------


class TestOBJExporter:
    """Tests for OBJ exporter."""
    
    def test_properties(self):
        """Test exporter properties."""
        exporter = OBJExporter()
        
        assert exporter.format == ExportFormat.OBJ
        assert exporter.file_extension == "obj"
        assert exporter.supports_mesh is True
        assert exporter.supports_point_cloud is False
        assert exporter.supports_vertex_colors is True
        assert exporter.supports_textures is True
    
    def test_export_mesh(self, sample_mesh, temp_dir):
        """Test OBJ mesh export."""
        exporter = OBJExporter()
        output_path = temp_dir / "test.obj"
        
        result = exporter.export_mesh(sample_mesh, output_path)
        
        assert result.success is True
        assert result.output_path.exists()
        assert result.vertex_count > 0
    
    def test_export_with_mtl(self, sample_mesh, temp_dir):
        """Test OBJ export with MTL file."""
        exporter = OBJExporter()
        output_path = temp_dir / "test_mtl.obj"
        
        result = exporter.export_mesh(
            sample_mesh,
            output_path,
            ExportOptions(obj_write_mtl=True),
        )
        
        assert result.success is True
        assert result.output_path.exists()
        
        # MTL file should be created
        mtl_path = output_path.with_suffix(".mtl")
        assert mtl_path.exists()
        assert mtl_path in result.additional_files
    
    def test_obj_file_format(self, sample_mesh, temp_dir):
        """Test that OBJ file has correct format."""
        exporter = OBJExporter()
        output_path = temp_dir / "test_format.obj"
        
        result = exporter.export_mesh(sample_mesh, output_path)
        
        # Read and verify format
        with open(result.output_path, 'r') as f:
            content = f.read()
            assert "# OBJ file" in content
            assert "v " in content  # Vertices
            assert "f " in content  # Faces


# -----------------------------------------------------------------------------
# GLB Exporter Tests
# -----------------------------------------------------------------------------


class TestGLBExporter:
    """Tests for GLB exporter."""
    
    def test_properties(self):
        """Test exporter properties."""
        exporter = GLBExporter()
        
        assert exporter.format == ExportFormat.GLB
        assert exporter.file_extension == "glb"
        assert exporter.supports_mesh is True
        assert exporter.supports_point_cloud is False
        assert exporter.supports_vertex_colors is True
    
    @pytest.mark.skipif(not GLBExporter.is_available(), reason="trimesh not installed")
    def test_export_mesh(self, sample_mesh, temp_dir):
        """Test GLB mesh export."""
        exporter = GLBExporter()
        output_path = temp_dir / "test.glb"
        
        result = exporter.export_mesh(sample_mesh, output_path)
        
        assert result.success is True
        assert result.output_path.exists()
        assert result.vertex_count > 0
    
    def test_export_without_trimesh(self, sample_mesh, temp_dir):
        """Test that export fails gracefully without trimesh."""
        # This test always runs but behavior depends on trimesh availability
        exporter = GLBExporter()
        output_path = temp_dir / "test.glb"
        
        result = exporter.export_mesh(sample_mesh, output_path)
        
        if GLBExporter.is_available():
            assert result.success is True
        else:
            assert result.success is False
            assert "trimesh" in result.error_message.lower()


# -----------------------------------------------------------------------------
# Convenience Function Tests
# -----------------------------------------------------------------------------


class TestConvenienceFunctions:
    """Tests for module-level convenience functions."""
    
    def test_get_exporter(self):
        """Test get_exporter function."""
        exporter = get_exporter("stl")
        assert isinstance(exporter, STLExporter)
        
        exporter = get_exporter(ExportFormat.PLY)
        assert isinstance(exporter, PLYExporter)
    
    def test_export_mesh_auto_format(self, sample_mesh, temp_dir):
        """Test export_mesh with auto format detection."""
        output_path = temp_dir / "model.ply"
        
        result = export_mesh(sample_mesh, output_path)
        
        assert result.success is True
        assert result.output_path.suffix == ".ply"
    
    def test_export_mesh_explicit_format(self, sample_mesh, temp_dir):
        """Test export_mesh with explicit format."""
        output_path = temp_dir / "model.bin"  # Wrong extension
        
        result = export_mesh(sample_mesh, output_path, format=ExportFormat.STL)
        
        assert result.success is True
        assert result.output_path.suffix == ".stl"
    
    def test_export_point_cloud_auto_format(self, sample_point_cloud, temp_dir):
        """Test export_point_cloud with auto format."""
        output_path = temp_dir / "points.ply"
        
        result = export_point_cloud(sample_point_cloud, output_path)
        
        assert result.success is True
    
    def test_export_point_cloud_unsupported_format(self, sample_point_cloud, temp_dir):
        """Test that point cloud export fails for unsupported formats."""
        output_path = temp_dir / "points.stl"
        
        result = export_point_cloud(sample_point_cloud, output_path)
        
        assert result.success is False
        assert "not support" in result.error_message.lower()


# -----------------------------------------------------------------------------
# Integration Tests
# -----------------------------------------------------------------------------


class TestExportIntegration:
    """Integration tests for export workflow."""
    
    def test_export_all_formats(self, sample_mesh, temp_dir):
        """Test exporting to all mesh formats."""
        formats_to_test = [
            ("test.stl", ExportFormat.STL),
            ("test.ply", ExportFormat.PLY),
            ("test.obj", ExportFormat.OBJ),
        ]
        
        for filename, fmt in formats_to_test:
            output_path = temp_dir / filename
            result = export_mesh(sample_mesh, output_path)
            
            assert result.success is True, f"Failed to export {fmt.value}"
            assert result.output_path.exists(), f"File not created for {fmt.value}"
    
    def test_export_with_preprocessing(self, sample_mesh, temp_dir):
        """Test export with mesh preprocessing options."""
        output_path = temp_dir / "preprocessed.ply"
        
        options = ExportOptions(
            simplify=True,
            target_faces=10,  # Very aggressive simplification
            center_origin=True,
            scale=10.0,
        )
        
        result = export_mesh(sample_mesh, output_path, options=options)
        
        assert result.success is True
        assert result.face_count <= 10 or result.face_count <= len(np.asarray(sample_mesh.triangles))

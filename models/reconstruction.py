"""
Reconstruction configuration models.
"""

from enum import Enum
from typing import Optional, List
from pydantic import BaseModel, Field


class ReconstructionEngine(str, Enum):
    """Available reconstruction engines."""
    PHOTOGRAMMETRY = "photogrammetry"  # RGB-only, structure from motion
    DEPTH_FUSION = "depth_fusion"  # RGBD TSDF fusion
    NEURAL = "neural"  # Future: neural reconstruction (NeRF, 3DGS)


class QualityPreset(str, Enum):
    """Quality presets for reconstruction."""
    PREVIEW = "preview"  # Fast, low quality for preview
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    ULTRA = "ultra"  # Maximum quality, slow


class PhotogrammetryConfig(BaseModel):
    """Configuration for photogrammetry reconstruction."""
    # Feature detection
    feature_type: str = "sift"  # sift, orb, akaze
    max_features: int = 8000
    
    # Matching
    match_ratio: float = 0.8  # Lowe's ratio test
    min_matches: int = 30
    
    # Bundle adjustment
    ba_iterations: int = 100
    ba_tolerance: float = 1e-6
    
    # Dense reconstruction
    dense_quality: QualityPreset = QualityPreset.MEDIUM
    depth_map_resolution: float = 1.0  # Scale factor
    
    # Meshing
    poisson_depth: int = 10
    poisson_scale: float = 1.1
    
    # Post-processing
    remove_outliers: bool = True
    outlier_std_ratio: float = 2.0
    simplify_mesh: bool = True
    target_faces: int = 100000


class DepthFusionConfig(BaseModel):
    """Configuration for RGBD depth fusion (TSDF)."""
    # Volume settings
    voxel_size: float = 0.005  # meters (5mm default)
    sdf_trunc: float = 0.04  # Truncation distance (meters)
    
    # Integration
    depth_scale: float = 1000.0  # Depth units per meter
    depth_max: float = 3.0  # Max depth to integrate (meters)
    
    # ICP settings for frame alignment
    icp_method: str = "colored"  # point_to_point, point_to_plane, colored
    icp_max_correspondence_distance: float = 0.05
    
    # Meshing
    mesh_extraction_method: str = "marching_cubes"
    
    # Post-processing
    remove_low_support: bool = True
    min_support_count: int = 3


class NeuralConfig(BaseModel):
    """Configuration for neural reconstruction (future)."""
    method: str = "gaussian_splatting"  # nerf, gaussian_splatting, instant_ngp
    iterations: int = 30000
    learning_rate: float = 0.001
    
    # Export settings
    export_mesh: bool = True
    mesh_resolution: int = 512


class ReconstructionConfig(BaseModel):
    """
    Complete reconstruction configuration.
    
    Specifies which engine to use and its parameters.
    """
    engine: ReconstructionEngine = ReconstructionEngine.PHOTOGRAMMETRY
    quality: QualityPreset = QualityPreset.MEDIUM
    
    # Engine-specific configs
    photogrammetry: PhotogrammetryConfig = Field(default_factory=PhotogrammetryConfig)
    depth_fusion: DepthFusionConfig = Field(default_factory=DepthFusionConfig)
    neural: NeuralConfig = Field(default_factory=NeuralConfig)
    
    # Output settings
    generate_pointcloud: bool = True
    generate_mesh: bool = True
    generate_texture: bool = True
    texture_resolution: int = 4096
    
    # Performance
    use_gpu: bool = True
    max_threads: int = 0  # 0 = auto
    
    @classmethod
    def from_preset(cls, quality: QualityPreset, engine: ReconstructionEngine = ReconstructionEngine.PHOTOGRAMMETRY) -> "ReconstructionConfig":
        """Create config from quality preset."""
        config = cls(engine=engine, quality=quality)
        
        # Adjust parameters based on quality
        if quality == QualityPreset.PREVIEW:
            config.photogrammetry.max_features = 2000
            config.photogrammetry.dense_quality = QualityPreset.LOW
            config.photogrammetry.target_faces = 20000
            config.texture_resolution = 1024
            config.depth_fusion.voxel_size = 0.01
            
        elif quality == QualityPreset.LOW:
            config.photogrammetry.max_features = 4000
            config.photogrammetry.target_faces = 50000
            config.texture_resolution = 2048
            config.depth_fusion.voxel_size = 0.008
            
        elif quality == QualityPreset.HIGH:
            config.photogrammetry.max_features = 12000
            config.photogrammetry.poisson_depth = 11
            config.photogrammetry.target_faces = 200000
            config.texture_resolution = 4096
            config.depth_fusion.voxel_size = 0.004
            
        elif quality == QualityPreset.ULTRA:
            config.photogrammetry.max_features = 20000
            config.photogrammetry.poisson_depth = 12
            config.photogrammetry.target_faces = 500000
            config.texture_resolution = 8192
            config.depth_fusion.voxel_size = 0.002
        
        return config

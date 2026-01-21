# NeoScanner 3D Scanning Pipeline - Architecture Plan

> NeoGuild Technologies - January 2026

## Overview

NeoScanner is a desktop 3D scanning application that uses OAK-D cameras (RGB+Depth) to capture and reconstruct 3D models of objects. This document outlines the architecture for the complete 3D scanning pipeline, from capture to export.

## Goals

1. **Real-time 6-DoF tracking** - Know exactly where the camera is for each frame
2. **High-quality 3D reconstruction** - Generate accurate meshes from RGB-D data
3. **Multiple export formats** - STL for 3D printing, GLB for web/AR, PLY/OBJ for editing
4. **User-friendly workflow** - Simple scan → reconstruct → export pipeline

---

## Technology Stack

| Component | Technology | Purpose |
|-----------|------------|---------|
| Camera | OAK-D (Luxonis) | RGB + Depth capture with IMU |
| Tracking | Spectacular AI SDK | Real-time VIO/SLAM pose estimation |
| Point Clouds | Open3D | Accumulation, filtering, normals |
| Meshing | Open3D TSDF | High-quality watertight mesh generation |
| Export | Open3D + trimesh | Multi-format export |
| UI | PySide6 + QML | Cross-platform desktop application |

### Why Spectacular AI?

- **Native OAK-D support** - First-class wrapper for depthai
- **Real-time 6-DoF VIO** - Visual-Inertial Odometry for accurate tracking
- **SLAM with loop closure** - Corrects drift when revisiting areas
- **Mapping API** - Provides keyframes, point clouds, and sparse map
- **Free for non-commercial** - Open source Python/C++ SDK

---

## Pipeline Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         NeoScanner 3D Scanning Pipeline                      │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                   │
│  │   CAPTURE    │───▶│   TRACKING   │───▶│   MAPPING    │                   │
│  │   (OAK-D)    │    │ (Spectacular │    │ (Keyframes + │                   │
│  │  RGB+Depth   │    │     AI)      │    │ Point Cloud) │                   │
│  └──────────────┘    └──────────────┘    └──────────────┘                   │
│         │                   │                   │                            │
│         ▼                   ▼                   ▼                            │
│  ┌──────────────┐    ┌──────────────┐    ┌──────────────┐                   │
│  │    RECORD    │    │    POSES     │    │ RECONSTRUCTION│                   │
│  │   (Frames)   │    │  (6-DoF)     │    │    (TSDF)     │                   │
│  └──────────────┘    └──────────────┘    └──────────────┘                   │
│                                                 │                            │
│                                                 ▼                            │
│                              ┌─────────────────────────────┐                │
│                              │          EXPORT             │                │
│                              │   STL / PLY / OBJ / GLB     │                │
│                              └─────────────────────────────┘                │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Module Structure

```
NeoScanner/
├── core/
│   ├── __init__.py
│   │
│   ├── capture/                    # Frame capture (existing, minor updates)
│   │   ├── __init__.py
│   │   ├── base.py                 # CaptureSource ABC, CaptureFrame
│   │   ├── frame_saver.py          # Async frame saving
│   │   └── oak/                    # OAK-D specific
│   │       ├── __init__.py
│   │       ├── capture.py
│   │       ├── device.py
│   │       └── calibration.py
│   │
│   ├── tracking/                   # NEW - 6-DoF pose tracking
│   │   ├── __init__.py
│   │   ├── base.py                 # TrackingProvider ABC
│   │   ├── types.py                # CameraPose, TrackedFrame, KeyframeData
│   │   └── spectacular/            # Spectacular AI integration
│   │       ├── __init__.py
│   │       ├── pipeline.py         # SpectacularPipeline (VIO+SLAM)
│   │       └── mapper.py           # MapperCallback handler
│   │
│   ├── scanning/                   # NEW - 3D scanning orchestration
│   │   ├── __init__.py
│   │   ├── session.py              # ScanSession - orchestrates capture+tracking
│   │   ├── point_cloud.py          # Point cloud accumulation & management
│   │   └── keyframe.py             # Keyframe management with poses
│   │
│   ├── reconstruction/             # REFACTOR - Mesh generation
│   │   ├── __init__.py
│   │   ├── base.py                 # ReconstructionEngine ABC (updated)
│   │   ├── tsdf/                   # NEW - TSDF volume integration
│   │   │   ├── __init__.py
│   │   │   └── engine.py           # TSDFEngine (Open3D)
│   │   ├── poisson/                # NEW - Poisson surface reconstruction
│   │   │   ├── __init__.py
│   │   │   └── engine.py           # PoissonEngine
│   │   └── photogrammetry/         # KEEP - RGB-only SfM (fallback)
│   │       ├── __init__.py
│   │       ├── engine.py
│   │       └── keyframe.py
│   │
│   ├── processing/                 # Mesh operations (existing)
│   │   ├── __init__.py
│   │   ├── mesh_ops.py             # Simplification, smoothing
│   │   └── export.py               # Legacy export (to be replaced)
│   │
│   ├── export/                     # NEW - Enhanced export system
│   │   ├── __init__.py
│   │   ├── base.py                 # Exporter ABC
│   │   ├── stl.py                  # STL export (3D printing)
│   │   ├── ply.py                  # PLY export (point clouds + meshes)
│   │   ├── obj.py                  # OBJ + MTL export
│   │   ├── glb.py                  # GLB/GLTF export (web/AR)
│   │   └── formats.py              # Format registry, validation
│   │
│   └── storage/                    # Project storage (existing)
│       ├── __init__.py
│       └── project_store.py
│
├── app/
│   ├── __init__.py
│   ├── main.py
│   │
│   ├── controllers/
│   │   ├── __init__.py
│   │   ├── app_controller.py       # Navigation, app state
│   │   ├── project_controller.py   # Project/session management
│   │   ├── capture_controller.py   # UPDATE - Integrate with tracking
│   │   ├── scanning_controller.py  # NEW - 3D scanning workflow
│   │   ├── reconstruction_controller.py  # UPDATE - Use new engines
│   │   └── export_controller.py    # NEW - Export workflow
│   │
│   ├── video_provider.py           # QML image provider for video
│   │
│   └── qml/
│       ├── main.qml
│       ├── themes/
│       │   └── NeoTheme.qml
│       ├── components/
│       └── screens/
│           ├── LaunchScreen.qml
│           ├── WorkspaceScreen.qml  # UPDATE - 3D preview, scanning controls
│           ├── ReviewScreen.qml
│           ├── SettingsScreen.qml
│           └── ExportScreen.qml     # NEW - Export options
│
├── models/
│   ├── __init__.py
│   ├── project.py
│   ├── session.py
│   ├── reconstruction.py
│   ├── scan.py                     # NEW - ScanData, ScanFrame
│   └── pose.py                     # NEW - CameraPose, Transform
│
└── tests/
    ├── unit/
    │   ├── test_capture.py
    │   ├── test_models.py
    │   ├── test_tracking.py        # NEW
    │   ├── test_reconstruction.py  # NEW
    │   └── test_export.py          # NEW
    └── integration/
        └── test_scanning.py        # NEW
```

---

## Core Type Definitions

### CameraPose (`core/tracking/types.py`)

```python
@dataclass
class CameraPose:
    """6-DoF camera pose in world coordinates."""
    timestamp: float
    position: np.ndarray      # (3,) - x, y, z in meters
    orientation: np.ndarray   # (4,) - quaternion (w, x, y, z)
    
    # Optional velocity for motion prediction
    velocity: Optional[np.ndarray] = None
    angular_velocity: Optional[np.ndarray] = None
    
    # Quality metrics
    tracking_status: str = "ok"  # ok, lost, initializing
    confidence: float = 1.0
    
    def to_matrix(self) -> np.ndarray:
        """Convert to 4x4 transformation matrix."""
        ...
    
    @classmethod
    def from_spectacular(cls, vio_output) -> "CameraPose":
        """Create from Spectacular AI VioOutput."""
        ...
```

### TrackedFrame (`core/tracking/types.py`)

```python
@dataclass
class TrackedFrame:
    """Frame with associated 6-DoF pose."""
    frame_index: int
    timestamp: float
    rgb: np.ndarray
    depth: Optional[np.ndarray]
    pose: CameraPose
    intrinsics: CameraIntrinsics
    
    # Quality metrics for keyframe selection
    sharpness: Optional[float] = None
    motion_blur: Optional[float] = None
```

### KeyframeData (`core/tracking/types.py`)

```python
@dataclass
class KeyframeData:
    """Keyframe selected for reconstruction."""
    id: int
    frame: TrackedFrame
    point_cloud: Optional[np.ndarray]  # Local point cloud from depth
    features: Optional[np.ndarray]     # 2D feature points
    feature_3d: Optional[np.ndarray]   # 3D feature positions in world
```

---

## Interface Definitions

### TrackingProvider (`core/tracking/base.py`)

```python
class TrackingProvider(ABC):
    """Abstract interface for 6-DoF pose tracking."""
    
    @abstractmethod
    def start(self, device_id: Optional[str] = None) -> bool:
        """Start tracking session."""
        pass
    
    @abstractmethod
    def stop(self) -> None:
        """Stop tracking session."""
        pass
    
    @abstractmethod
    def get_pose(self) -> Optional[CameraPose]:
        """Get current camera pose."""
        pass
    
    @abstractmethod
    def get_frame(self) -> Optional[TrackedFrame]:
        """Get current frame with pose."""
        pass
    
    @property
    @abstractmethod
    def is_tracking(self) -> bool:
        """Whether tracking is active and healthy."""
        pass
    
    @property
    @abstractmethod
    def has_slam(self) -> bool:
        """Whether SLAM (loop closure) is enabled."""
        pass
    
    # Callbacks
    def set_frame_callback(self, callback: Callable[[TrackedFrame], None]) -> None:
        """Set callback for new tracked frames."""
        ...
    
    def set_keyframe_callback(self, callback: Callable[[KeyframeData], None]) -> None:
        """Set callback for new SLAM keyframes."""
        ...
```

### ReconstructionEngine (`core/reconstruction/base.py`)

```python
class ReconstructionEngine(ABC):
    """Abstract reconstruction engine for mesh generation."""
    
    @abstractmethod
    def add_frame(self, frame: TrackedFrame) -> None:
        """Add a frame with pose to the reconstruction."""
        pass
    
    @abstractmethod
    def add_keyframe(self, keyframe: KeyframeData) -> None:
        """Add a keyframe to the reconstruction."""
        pass
    
    @abstractmethod
    def reconstruct(self) -> ReconstructionResult:
        """Finalize reconstruction and return result."""
        pass
    
    @abstractmethod
    def get_point_cloud(self) -> Optional[np.ndarray]:
        """Get current point cloud (Nx3 or Nx6 with colors)."""
        pass
    
    @abstractmethod
    def get_mesh(self) -> Optional[TriangleMesh]:
        """Get current mesh if available."""
        pass
    
    @property
    @abstractmethod
    def supports_incremental(self) -> bool:
        """Whether engine supports real-time incremental updates."""
        pass
```

### Exporter (`core/export/base.py`)

```python
class Exporter(ABC):
    """Abstract mesh/point cloud exporter."""
    
    @property
    @abstractmethod
    def format_name(self) -> str:
        """Human-readable format name."""
        pass
    
    @property
    @abstractmethod
    def file_extension(self) -> str:
        """File extension (e.g., 'stl', 'ply')."""
        pass
    
    @property
    @abstractmethod
    def supports_mesh(self) -> bool:
        pass
    
    @property
    @abstractmethod
    def supports_point_cloud(self) -> bool:
        pass
    
    @property
    @abstractmethod
    def supports_textures(self) -> bool:
        pass
    
    @property
    @abstractmethod
    def supports_colors(self) -> bool:
        pass
    
    @abstractmethod
    def export_mesh(
        self,
        mesh: TriangleMesh,
        output_path: Path,
        options: ExportOptions,
    ) -> ExportResult:
        pass
    
    @abstractmethod
    def export_point_cloud(
        self,
        points: np.ndarray,
        output_path: Path,
        colors: Optional[np.ndarray] = None,
        normals: Optional[np.ndarray] = None,
    ) -> ExportResult:
        pass
```

---

## Reconstruction Engines

### 1. TSDFEngine (Primary - for RGB-D)

**Best for**: Object scanning with OAK-D depth data

```python
class TSDFEngine(ReconstructionEngine):
    """
    TSDF (Truncated Signed Distance Function) volume integration.
    
    Uses Open3D's ScalableTSDFVolume for:
    - Real-time incremental integration
    - High-quality watertight meshes
    - Efficient memory usage with spatial hashing
    """
    
    def __init__(
        self,
        voxel_size: float = 0.005,  # 5mm voxels for detail
        sdf_trunc: float = 0.04,    # 4cm truncation distance
        depth_scale: float = 1000.0,
        depth_max: float = 3.0,     # Max depth in meters
    ):
        ...
```

**Pipeline**:
1. Receive TrackedFrame with RGB, depth, and pose
2. Create Open3D RGBDImage
3. Integrate into TSDF volume with camera pose
4. Extract mesh using marching cubes
5. Optional: simplify and smooth mesh

### 2. PoissonEngine (Secondary - for point clouds)

**Best for**: Smooth surfaces from accumulated point clouds

```python
class PoissonEngine(ReconstructionEngine):
    """
    Poisson surface reconstruction from point clouds.
    
    Best when you have a dense, oriented point cloud
    and want smooth, watertight output.
    """
```

### 3. PhotogrammetryEngine (Fallback - RGB only)

**Best for**: When depth is unavailable or unreliable

Existing implementation using SIFT/ORB feature matching and triangulation.

---

## Export Formats

| Format | Extension | Mesh | Point Cloud | Colors | Textures | Use Case |
|--------|-----------|------|-------------|--------|----------|----------|
| **STL** | .stl | Yes | No | No | No | 3D printing |
| **PLY** | .ply | Yes | Yes | Yes | No | Editing, archival |
| **OBJ** | .obj | Yes | No | Yes | Yes | 3D software |
| **GLB** | .glb | Yes | No | Yes | Yes | Web, AR/VR |
| **GLTF** | .gltf | Yes | No | Yes | Yes | Web (separate files) |

### Export Options

```python
@dataclass
class ExportOptions:
    # Mesh processing
    simplify: bool = False
    target_faces: int = 100000
    smooth: bool = False
    smooth_iterations: int = 1
    
    # Coordinate system
    up_axis: str = "Y"  # Y-up (default) or Z-up
    scale: float = 1.0  # Scale factor
    center: bool = True  # Center at origin
    
    # Colors/textures
    include_vertex_colors: bool = True
    include_textures: bool = True
    texture_resolution: int = 2048
    
    # Format-specific
    binary: bool = True  # Binary vs ASCII (PLY, STL)
```

---

## Scanning Workflow

### User Flow

1. **Start Scan**
   - User clicks "Start Scan" in WorkspaceScreen
   - SpectacularPipeline starts VIO tracking
   - Live RGB feed displayed with tracking status overlay

2. **Capture**
   - User slowly moves camera around object
   - Real-time pose displayed (position, orientation)
   - Point cloud accumulates in 3D preview
   - Keyframes automatically selected by SLAM

3. **Stop Scan**
   - User clicks "Stop Scan"
   - Final pose graph optimized (loop closures)
   - TSDF integration runs on all keyframes

4. **Reconstruct**
   - Mesh extracted from TSDF volume
   - Post-processing applied (smooth, simplify)
   - Preview shown to user

5. **Export**
   - User selects format(s) and options
   - Files exported to session output directory

### Quality Indicators

- **Tracking Status**: OK / Lost / Initializing
- **Frame Count**: Total frames captured
- **Keyframe Count**: SLAM keyframes selected
- **Coverage**: Estimated object coverage %
- **Point Count**: Points in accumulated cloud

---

## Dependencies

### New Dependencies to Add

```toml
[project.dependencies]
# Existing
PySide6 = "^6.6.0"
loguru = "^0.7.0"
pydantic = "^2.0.0"
opencv-python = "^4.9.0"
numpy = "^1.26.0"
depthai = "^2.31.0"

# New - Tracking
spectacularAI = { version = "^1.49", extras = ["full"] }

# New - 3D Processing (Open3D already partially used)
open3d = "^0.19.0"
trimesh = "^4.0.0"

# New - Export
numpy-stl = "^3.1.0"      # STL export
pygltflib = "^1.16.0"     # GLB/GLTF export
```

---

## Implementation Roadmap

### Phase 1: Spectacular AI Integration (Week 1)

**Goal**: Get real-time 6-DoF poses from OAK-D

- [ ] Add `spectacularAI[full]` to dependencies
- [ ] Create `core/tracking/` module structure
- [ ] Implement `core/tracking/types.py` (CameraPose, TrackedFrame, etc.)
- [ ] Implement `core/tracking/base.py` (TrackingProvider ABC)
- [ ] Implement `core/tracking/spectacular/pipeline.py`
- [ ] Create `ScanningController` with tracking integration
- [ ] Test: Verify real-time pose output in console

**Deliverable**: Camera pose displayed in UI during capture

### Phase 2: Scanning Session Management (Week 2)

**Goal**: Accumulate keyframes and point clouds during scanning

- [ ] Implement `core/scanning/session.py` (ScanSession)
- [ ] Implement `core/scanning/point_cloud.py` (accumulation, filtering)
- [ ] Implement `core/scanning/keyframe.py` (keyframe management)
- [ ] Add point cloud preview to WorkspaceScreen
- [ ] Store scan data in session (frames, poses, point cloud)
- [ ] Test: Visualize accumulated point cloud after scan

**Deliverable**: 3D point cloud preview during/after scanning

### Phase 3: TSDF Reconstruction (Week 3)

**Goal**: Generate high-quality meshes from RGB-D + poses

- [ ] Implement `core/reconstruction/tsdf/engine.py`
- [ ] Add incremental TSDF integration during capture
- [ ] Implement mesh extraction and post-processing
- [ ] Update `ReconstructionController` to use TSDF engine
- [ ] Add mesh preview to ReviewScreen
- [ ] Test: Generate mesh from captured scan

**Deliverable**: Watertight mesh from object scan

### Phase 4: Export System (Week 4)

**Goal**: Export to multiple formats for different use cases

- [ ] Implement `core/export/base.py` (Exporter ABC, registry)
- [ ] Implement `core/export/stl.py` (3D printing)
- [ ] Implement `core/export/ply.py` (point clouds + meshes)
- [ ] Implement `core/export/obj.py` (with materials)
- [ ] Implement `core/export/glb.py` (web/AR)
- [ ] Create `ExportController` for QML
- [ ] Add ExportScreen with format selection
- [ ] Test: Export to all formats, verify in external software

**Deliverable**: Working export to STL, PLY, OBJ, GLB

### Phase 5: UI Polish & Testing (Week 5)

**Goal**: Smooth user experience and robust operation

- [ ] Add scanning progress overlay (tracking status, frame count)
- [ ] Add reconstruction progress with stage indicators
- [ ] Add export progress and success confirmation
- [ ] Implement error handling with user-friendly messages
- [ ] Add scan quality indicators (coverage, point density)
- [ ] Write integration tests for full workflow
- [ ] Performance optimization (memory, threading)
- [ ] Test: Full end-to-end scan of various objects

**Deliverable**: Polished scanning application ready for use

---

## Success Criteria

1. **Tracking**: Stable 6-DoF tracking at 30 FPS with < 1cm drift for table-sized objects
2. **Reconstruction**: Generate watertight mesh with < 1mm accuracy
3. **Export**: Successfully export to all formats, importable in Blender/Cura
4. **Performance**: Complete scan → mesh → export in < 2 minutes for small objects
5. **Usability**: Non-technical user can complete scan workflow without documentation

---

## References

- [Spectacular AI SDK Documentation](https://spectacularai.github.io/docs/sdk/)
- [Spectacular AI OAK-D Wrapper](https://spectacularai.github.io/docs/sdk/wrappers/oak.html)
- [Open3D TSDF Integration](http://www.open3d.org/docs/release/tutorial/pipelines/rgbd_integration.html)
- [Open3D Surface Reconstruction](http://www.open3d.org/docs/release/tutorial/geometry/surface_reconstruction.html)
- [Luxonis DepthAI Documentation](https://docs.luxonis.com/)

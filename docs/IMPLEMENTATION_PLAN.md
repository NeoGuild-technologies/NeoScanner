# NeoScanner Full Implementation Plan

## Executive Summary

This document outlines the complete end-to-end implementation plan for NeoScanner, a production-quality desktop 3D scanning application. Based on research of Open3D reconstruction pipelines, Intel RealSense SDK, Luxonis DepthAI, and Qt Quick 3D, this plan provides a realistic roadmap for building a professional scanning tool.

---

## Phase 1: Core Infrastructure (Weeks 1-2)

### 1.1 Camera Abstraction Layer

**Goal:** Robust camera interface supporting RealSense D435 and OAK-D Pro with seamless switching.

#### Key Implementation Details:

```python
# core/camera/manager.py - Central camera management
class CameraManager:
    """
    Manages camera lifecycle, auto-detection, and hot-plug events.
    Uses USB hotplug monitoring for device connect/disconnect.
    """
    
    def __init__(self):
        self._backends: Dict[str, CameraBackend] = {}
        self._active_backend: Optional[CameraBackend] = None
        self._frame_queue: Queue[CameraFrame] = Queue(maxsize=10)
        self._capture_thread: Optional[Thread] = None
    
    def auto_detect(self) -> List[DeviceInfo]:
        """Scan all backends for connected devices."""
        
    def connect(self, device_id: str) -> bool:
        """Connect to device, handling backend selection automatically."""
        
    def start_capture(self, config: StreamConfig, callback: Callable) -> bool:
        """Start threaded capture with frame callback."""
```

#### RealSense Backend (pyrealsense2):

```python
# Key pipeline setup
pipeline = rs.pipeline()
config = rs.config()
config.enable_stream(rs.stream.depth, 1280, 720, rs.format.z16, 30)
config.enable_stream(rs.stream.color, 1280, 720, rs.format.rgb8, 30)

# Alignment for depth-to-color registration
align = rs.align(rs.stream.color)

# Temporal and spatial filtering
temporal = rs.temporal_filter()
spatial = rs.spatial_filter()
hole_filling = rs.hole_filling_filter()
```

#### OAK-D Backend (depthai):

```python
# Pipeline construction
pipeline = dai.Pipeline()

# Stereo depth configuration
stereo = pipeline.create(dai.node.StereoDepth)
stereo.setDefaultProfilePreset(dai.node.StereoDepth.PresetMode.HIGH_ACCURACY)
stereo.setLeftRightCheck(True)
stereo.setSubpixel(True)
stereo.setExtendedDisparity(False)

# RGB + depth alignment
stereo.setDepthAlign(dai.CameraBoardSocket.CAM_A)
```

### 1.2 Frame Processing Pipeline

```
┌─────────────┐    ┌──────────────┐    ┌─────────────┐    ┌────────────┐
│   Camera    │───>│ Depth Filter │───>│  Alignment  │───>│Frame Buffer│
│   Backend   │    │  (temporal,  │    │  (to RGB)   │    │  (queue)   │
└─────────────┘    │   spatial)   │    └─────────────┘    └────────────┘
                   └──────────────┘
```

### 1.3 Data Models (Pydantic)

```python
# models/project.py
class Project(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    name: str
    description: str = ""
    created: datetime = Field(default_factory=datetime.now)
    modified: datetime = Field(default_factory=datetime.now)
    settings: ProjectSettings = Field(default_factory=ProjectSettings)
    
class ProjectSettings(BaseModel):
    default_voxel_size: float = 0.005
    default_depth_range: Tuple[float, float] = (0.1, 4.0)
    default_export_format: str = "glb"

# models/session.py
class ScanSession(BaseModel):
    id: str = Field(default_factory=lambda: uuid4().hex[:12])
    project_id: str
    name: str
    created: datetime
    duration_seconds: float = 0
    frame_count: int = 0
    status: SessionStatus = SessionStatus.CREATED
    reconstruction_config: ReconstructionConfig
    
class ReconstructionConfig(BaseModel):
    voxel_size: float = 0.005
    sdf_trunc: float = 0.04  # 8x voxel size typical
    depth_scale: float = 1000.0
    depth_min: float = 0.1
    depth_max: float = 4.0
    color_type: str = "RGB"  # RGB or None
```

---

## Phase 2: 3D Reconstruction Pipeline (Weeks 3-5)

### 2.1 Open3D Tensor-based TSDF Integration

**Key insight from research:** Open3D's Tensor API (`open3d.t.geometry.VoxelBlockGrid`) provides GPU-accelerated TSDF fusion that's significantly faster than the legacy API.

```python
# core/reconstruction/tsdf_volume.py
import open3d as o3d
import open3d.core as o3c

class TSDFVolume:
    """
    GPU-accelerated TSDF volume using Open3D VoxelBlockGrid.
    Supports real-time integration at 30+ FPS.
    """
    
    def __init__(
        self,
        voxel_size: float = 0.005,
        sdf_trunc: float = 0.04,
        device: str = "CUDA:0"  # Falls back to CPU if no CUDA
    ):
        self.device = o3c.Device(device)
        self.voxel_size = voxel_size
        self.sdf_trunc = sdf_trunc
        
        # VoxelBlockGrid - scalable TSDF implementation
        self.volume = o3d.t.geometry.VoxelBlockGrid(
            attr_names=('tsdf', 'weight', 'color'),
            attr_dtypes=(o3c.float32, o3c.float32, o3c.float32),
            attr_channels=((1,), (1,), (3,)),
            voxel_size=voxel_size,
            block_resolution=16,
            block_count=100000,
            device=self.device
        )
        
    def integrate(
        self,
        depth: np.ndarray,
        color: np.ndarray,
        intrinsics: CameraIntrinsics,
        extrinsics: np.ndarray  # 4x4 camera pose
    ) -> None:
        """Integrate a single RGBD frame into the volume."""
        
        depth_tensor = o3c.Tensor(depth, device=self.device)
        color_tensor = o3c.Tensor(color, device=self.device)
        
        intrinsic_tensor = o3c.Tensor(intrinsics.to_matrix(), device=self.device)
        extrinsic_tensor = o3c.Tensor(extrinsics, device=self.device)
        
        # Frustum block selection (only allocate voxels in view)
        frustum_block_coords = self.volume.compute_unique_block_coordinates(
            depth_tensor,
            intrinsic_tensor,
            extrinsic_tensor,
            self.sdf_trunc,
            depth_max=4.0
        )
        
        # Integrate
        self.volume.integrate(
            frustum_block_coords,
            depth_tensor,
            color_tensor,
            intrinsic_tensor,
            extrinsic_tensor,
            self.sdf_trunc,
            depth_max=4.0
        )
    
    def extract_mesh(self) -> o3d.t.geometry.TriangleMesh:
        """Extract triangle mesh using marching cubes."""
        return self.volume.extract_triangle_mesh()
    
    def extract_point_cloud(self) -> o3d.t.geometry.PointCloud:
        """Extract point cloud from TSDF surface."""
        return self.volume.extract_point_cloud()
```

### 2.2 Pose Estimation / Odometry

**Two-stage approach:**

1. **Frame-to-frame odometry** for real-time tracking
2. **Frame-to-model ICP** for drift correction

```python
# core/reconstruction/odometry.py
class RGBDOdometry:
    """
    Multi-scale RGBD odometry using Open3D's tensor implementation.
    Combines intensity and depth for robust tracking.
    """
    
    def __init__(self):
        self.method = o3d.t.pipelines.odometry.Method.Hybrid
        self.criteria = o3d.t.pipelines.odometry.OdometryConvergenceCriteria(
            max_iteration=10  # Per scale level
        )
        
    def compute(
        self,
        source_rgbd: o3d.t.geometry.RGBDImage,
        target_rgbd: o3d.t.geometry.RGBDImage,
        intrinsics: o3c.Tensor,
        init_transform: np.ndarray = np.eye(4)
    ) -> Tuple[np.ndarray, float]:
        """
        Compute relative transform between frames.
        Returns (4x4 transform, fitness score).
        """
        result = o3d.t.pipelines.odometry.rgbd_odometry_multi_scale(
            source_rgbd,
            target_rgbd,
            intrinsics,
            o3c.Tensor(init_transform),
            depth_scale=1000.0,
            depth_max=4.0,
            criteria_list=[self.criteria] * 3,  # 3 scale levels
            method=self.method
        )
        return result.transformation.numpy(), result.fitness
```

### 2.3 Tracking Quality Assessment

```python
# core/reconstruction/tracking.py
@dataclass
class TrackingQuality:
    fitness: float          # ICP fitness (0-1)
    inlier_rmse: float      # Registration error in meters
    frame_overlap: float    # Overlap with previous frame
    drift_estimate: float   # Cumulative drift estimate
    
    @property
    def quality_score(self) -> float:
        """Combined quality score (0-100)."""
        return min(100, self.fitness * 80 + (1 - min(self.inlier_rmse, 0.1) / 0.1) * 20)
    
    @property
    def status(self) -> str:
        if self.quality_score > 70:
            return "good"
        elif self.quality_score > 40:
            return "warning"
        return "lost"
```

---

## Phase 3: Qt Quick 3D Integration (Weeks 4-6)

### 3.1 3D Viewer Architecture

**Key decision:** Use Qt Quick 3D instead of embedding Open3D/VTK viewer. This provides:
- Native QML integration
- GPU-accelerated rendering
- Consistent look with UI
- Better performance with Qt scene graph

```qml
// app/qml/components/scan/NeoSceneView.qml
import QtQuick 2.15
import QtQuick3D 1.15
import QtQuick3D.Helpers 1.15

View3D {
    id: sceneView
    
    // Camera with orbit controls
    PerspectiveCamera {
        id: camera
        position: Qt.vector3d(0, 1, 3)
        eulerRotation.x: -20
    }
    
    // Orbit controller
    OrbitCameraController {
        anchors.fill: parent
        origin: Qt.vector3d(0, 0, 0)
        camera: camera
    }
    
    // Environment
    environment: SceneEnvironment {
        clearColor: "#0B1224"
        backgroundMode: SceneEnvironment.Color
        antialiasingMode: SceneEnvironment.MSAA
        antialiasingQuality: SceneEnvironment.High
    }
    
    // Lighting
    DirectionalLight {
        eulerRotation.x: -30
        eulerRotation.y: -30
        ambientColor: Qt.rgba(0.3, 0.3, 0.35, 1.0)
    }
    
    // Point cloud geometry (custom)
    Model {
        id: pointCloudModel
        visible: showPointCloud
        geometry: PointCloudGeometry {
            id: pointCloudGeometry
        }
        materials: [
            CustomMaterial {
                shadingMode: CustomMaterial.Unshaded
                vertexShader: "shaders/pointcloud.vert"
                fragmentShader: "shaders/pointcloud.frag"
            }
        ]
    }
    
    // Mesh model
    Model {
        id: meshModel
        visible: showMesh
        geometry: meshGeometry
        materials: [
            PrincipledMaterial {
                baseColor: "#ffffff"
                roughness: 0.6
                metalness: 0.0
            }
        ]
    }
}
```

### 3.2 Custom Point Cloud Geometry

```python
# app/geometry/point_cloud_geometry.py
from PySide6.QtQuick3D import QQuick3DGeometry
from PySide6.QtCore import Property, Signal, Slot
import numpy as np

class PointCloudGeometry(QQuick3DGeometry):
    """
    Custom QQuick3D geometry for point cloud rendering.
    Efficiently updates point data from Python.
    """
    
    pointsChanged = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._points = np.array([], dtype=np.float32)
        self._colors = np.array([], dtype=np.float32)
        self._point_count = 0
        
    @Slot(object, object)
    def updatePoints(self, points: np.ndarray, colors: np.ndarray):
        """
        Update point cloud data.
        points: Nx3 float32 array
        colors: Nx3 float32 array (0-1 range)
        """
        self._points = points.astype(np.float32).flatten()
        self._colors = colors.astype(np.float32).flatten()
        self._point_count = len(points)
        
        self.clear()
        
        # Interleaved vertex data: position (3) + color (3)
        stride = 6 * 4  # 6 floats * 4 bytes
        
        # Interleave position and color
        vertex_data = np.empty((self._point_count, 6), dtype=np.float32)
        vertex_data[:, :3] = points
        vertex_data[:, 3:] = colors
        
        self.setVertexData(vertex_data.tobytes())
        self.setStride(stride)
        self.setBounds(
            points.min(axis=0).tolist(),
            points.max(axis=0).tolist()
        )
        
        self.addAttribute(
            QQuick3DGeometry.Attribute.PositionSemantic,
            0, QQuick3DGeometry.Attribute.F32Type
        )
        self.addAttribute(
            QQuick3DGeometry.Attribute.ColorSemantic,
            3 * 4, QQuick3DGeometry.Attribute.F32Type
        )
        
        self.setPrimitiveType(QQuick3DGeometry.PrimitiveType.Points)
        self.update()
        self.pointsChanged.emit()
```

---

## Phase 4: Real-Time Scanning Pipeline (Weeks 5-7)

### 4.1 Scan Session Controller

```python
# app/controllers/scan_controller.py
class ScanController(QObject):
    """
    Orchestrates the scanning process:
    - Frame acquisition
    - Pose estimation
    - TSDF integration
    - Quality monitoring
    - Preview updates
    """
    
    # Signals
    scanStarted = Signal()
    scanStopped = Signal()
    frameProcessed = Signal(int, float)  # frame_count, quality
    previewUpdated = Signal()
    trackingLost = Signal()
    
    def __init__(self, camera_controller, parent=None):
        super().__init__(parent)
        self._camera = camera_controller
        self._volume: Optional[TSDFVolume] = None
        self._odometry = RGBDOdometry()
        self._pose = np.eye(4)
        self._is_scanning = False
        self._frame_count = 0
        self._processing_pool = ThreadPoolExecutor(max_workers=2)
        
        # Preview throttling (update at 10 Hz max)
        self._preview_timer = QTimer()
        self._preview_timer.timeout.connect(self._update_preview)
        self._preview_timer.setInterval(100)
        
        # Quality history for drift detection
        self._quality_history: Deque[TrackingQuality] = deque(maxlen=30)
        
    @Slot()
    def startScan(self, config: ReconstructionConfig):
        """Begin a new scan session."""
        self._volume = TSDFVolume(
            voxel_size=config.voxel_size,
            sdf_trunc=config.sdf_trunc,
            device="CUDA:0" if self._has_cuda() else "CPU:0"
        )
        self._pose = np.eye(4)
        self._frame_count = 0
        self._is_scanning = True
        self._prev_frame: Optional[CameraFrame] = None
        
        # Connect to camera frames
        self._camera.frameReady.connect(self._on_frame)
        self._preview_timer.start()
        self.scanStarted.emit()
        
    @Slot()
    def stopScan(self):
        """Stop scanning and finalize reconstruction."""
        self._is_scanning = False
        self._preview_timer.stop()
        self._camera.frameReady.disconnect(self._on_frame)
        self.scanStopped.emit()
        
    def _on_frame(self, frame: CameraFrame):
        """Process incoming camera frame."""
        if not self._is_scanning:
            return
            
        # Submit to processing pool (non-blocking)
        future = self._processing_pool.submit(
            self._process_frame, frame
        )
        future.add_done_callback(self._on_frame_processed)
        
    def _process_frame(self, frame: CameraFrame) -> TrackingQuality:
        """Process frame (runs in thread pool)."""
        # Convert to Open3D RGBD
        rgbd = self._create_rgbd(frame)
        
        # Compute odometry
        if self._prev_frame is not None:
            prev_rgbd = self._create_rgbd(self._prev_frame)
            transform, fitness = self._odometry.compute(
                prev_rgbd, rgbd,
                frame.intrinsics.to_tensor(),
                np.eye(4)
            )
            self._pose = self._pose @ transform
        
        # Integrate into TSDF
        self._volume.integrate(
            frame.depth,
            frame.rgb,
            frame.intrinsics,
            self._pose
        )
        
        self._prev_frame = frame
        self._frame_count += 1
        
        return TrackingQuality(
            fitness=fitness,
            inlier_rmse=0.01,  # Would come from ICP
            frame_overlap=0.8,
            drift_estimate=0.0
        )
```

### 4.2 Frame Processing Pipeline

```
┌──────────┐    ┌───────────┐    ┌──────────┐    ┌─────────┐    ┌────────┐
│  Camera  │───>│  Filter   │───>│ Odometry │───>│  TSDF   │───>│Quality │
│  Frame   │    │ Pipeline  │    │  (pose)  │    │Integrate│    │ Check  │
└──────────┘    └───────────┘    └──────────┘    └─────────┘    └────────┘
     │                                                               │
     │                                                               v
     │          ┌───────────┐    ┌──────────┐    ┌─────────┐    ┌────────┐
     └─────────>│  Preview  │<───│  Mesh    │<───│ Extract │<───│Throttle│
                │   View    │    │ Update   │    │  (10Hz) │    │ Timer  │
                └───────────┘    └──────────┘    └─────────┘    └────────┘
```

---

## Phase 5: Post-Processing Tools (Weeks 7-9)

### 5.1 Processing Pipeline

```python
# core/processing/pipeline.py
class ProcessingPipeline:
    """
    Chainable post-processing operations.
    Supports undo/redo via command pattern.
    """
    
    def __init__(self, mesh: o3d.geometry.TriangleMesh):
        self._original = mesh
        self._current = copy.deepcopy(mesh)
        self._history: List[ProcessingCommand] = []
        self._history_index = -1
        
    def apply(self, command: ProcessingCommand) -> bool:
        """Apply a processing command."""
        # Truncate forward history
        self._history = self._history[:self._history_index + 1]
        
        # Execute
        result = command.execute(self._current)
        if result:
            self._current = result
            self._history.append(command)
            self._history_index += 1
            return True
        return False
        
    def undo(self) -> bool:
        """Undo last operation."""
        if self._history_index < 0:
            return False
        # Re-apply all commands except last
        self._current = copy.deepcopy(self._original)
        for cmd in self._history[:self._history_index]:
            self._current = cmd.execute(self._current)
        self._history_index -= 1
        return True
```

### 5.2 Processing Commands

```python
# core/processing/commands.py
class NoiseFilterCommand(ProcessingCommand):
    """Statistical outlier removal."""
    
    def __init__(self, nb_neighbors: int = 20, std_ratio: float = 2.0):
        self.nb_neighbors = nb_neighbors
        self.std_ratio = std_ratio
        
    def execute(self, mesh: o3d.geometry.TriangleMesh):
        # Convert to point cloud for filtering
        pcd = mesh.sample_points_poisson_disk(number_of_points=100000)
        pcd, _ = pcd.remove_statistical_outlier(
            nb_neighbors=self.nb_neighbors,
            std_ratio=self.std_ratio
        )
        # Reconstruct mesh (Poisson)
        return o3d.geometry.TriangleMesh.create_from_point_cloud_poisson(pcd)[0]


class SmoothCommand(ProcessingCommand):
    """Laplacian mesh smoothing."""
    
    def __init__(self, iterations: int = 5, lambda_filter: float = 0.5):
        self.iterations = iterations
        self.lambda_filter = lambda_filter
        
    def execute(self, mesh: o3d.geometry.TriangleMesh):
        return mesh.filter_smooth_laplacian(
            number_of_iterations=self.iterations,
            lambda_filter=self.lambda_filter
        )


class DecimateCommand(ProcessingCommand):
    """Mesh decimation using quadric error."""
    
    def __init__(self, target_ratio: float = 0.5):
        self.target_ratio = target_ratio
        
    def execute(self, mesh: o3d.geometry.TriangleMesh):
        target_triangles = int(len(mesh.triangles) * self.target_ratio)
        return mesh.simplify_quadric_decimation(target_triangles)


class HoleFillCommand(ProcessingCommand):
    """Fill holes in mesh."""
    
    def execute(self, mesh: o3d.geometry.TriangleMesh):
        # Use trimesh for hole filling (more robust)
        import trimesh
        tm = trimesh.Trimesh(
            vertices=np.asarray(mesh.vertices),
            faces=np.asarray(mesh.triangles)
        )
        trimesh.repair.fill_holes(tm)
        
        result = o3d.geometry.TriangleMesh()
        result.vertices = o3d.utility.Vector3dVector(tm.vertices)
        result.triangles = o3d.utility.Vector3iVector(tm.faces)
        result.compute_vertex_normals()
        return result
```

---

## Phase 6: Export System (Weeks 8-9)

### 6.1 Export Formats

```python
# core/storage/export.py
class ExportManager:
    """
    Handles export to various 3D formats.
    Uses Open3D and trimesh for format support.
    """
    
    SUPPORTED_MESH_FORMATS = {
        "obj": "Wavefront OBJ",
        "stl": "STL (binary)",
        "ply": "PLY (binary)",
        "glb": "glTF Binary",
        "gltf": "glTF JSON",
        "fbx": "Autodesk FBX",  # Requires FBX SDK
    }
    
    SUPPORTED_POINTCLOUD_FORMATS = {
        "ply": "PLY (binary)",
        "xyz": "XYZ ASCII",
        "pts": "PTS with intensity",
        "pcd": "Point Cloud Data",
        "las": "LAS/LAZ",  # Requires laspy
    }
    
    def export_mesh(
        self,
        mesh: o3d.geometry.TriangleMesh,
        path: Path,
        format: str,
        options: ExportOptions
    ) -> bool:
        """Export mesh to file."""
        
        if format == "glb":
            return self._export_gltf(mesh, path, binary=True, options=options)
        elif format == "gltf":
            return self._export_gltf(mesh, path, binary=False, options=options)
        elif format in ("obj", "stl", "ply"):
            return o3d.io.write_triangle_mesh(str(path), mesh)
        else:
            raise ValueError(f"Unsupported format: {format}")
    
    def _export_gltf(
        self,
        mesh: o3d.geometry.TriangleMesh,
        path: Path,
        binary: bool,
        options: ExportOptions
    ) -> bool:
        """Export to glTF/GLB using trimesh."""
        import trimesh
        
        tm = trimesh.Trimesh(
            vertices=np.asarray(mesh.vertices),
            faces=np.asarray(mesh.triangles),
            vertex_colors=np.asarray(mesh.vertex_colors) if mesh.has_vertex_colors() else None
        )
        
        # Apply scale if needed
        if options.scale != 1.0:
            tm.apply_scale(options.scale)
        
        # Export
        tm.export(str(path), file_type="glb" if binary else "gltf")
        return True
```

### 6.2 Export Presets

```python
# Blender-friendly preset
BLENDER_PRESET = ExportOptions(
    format="glb",
    scale=1.0,
    up_axis="Z",
    include_vertex_colors=True,
    include_normals=True,
)

# Unity preset (Y-up, meters)
UNITY_PRESET = ExportOptions(
    format="fbx",
    scale=1.0,
    up_axis="Y",
    include_vertex_colors=True,
)

# Print-ready preset (STL, millimeters)
PRINT_PRESET = ExportOptions(
    format="stl",
    scale=1000.0,  # meters to mm
    ensure_manifold=True,
)
```

---

## Phase 7: Raw Recording & Playback (Weeks 9-10)

### 7.1 Recording Format

```python
# core/storage/recording.py
class RecordingFormat:
    """
    Custom recording format for RGB-D sequences.
    Structure:
    
    recording/
    ├── metadata.json      # Recording info, camera intrinsics
    ├── frames/
    │   ├── 000000_rgb.jpg
    │   ├── 000000_depth.png  # 16-bit PNG
    │   ├── 000001_rgb.jpg
    │   └── ...
    └── timestamps.csv     # Frame timestamps
    """
    
    @staticmethod
    def save_frame(
        frame: CameraFrame,
        frame_dir: Path,
        frame_index: int
    ):
        prefix = f"{frame_index:06d}"
        
        # RGB as JPEG (fast, reasonable size)
        cv2.imwrite(
            str(frame_dir / f"{prefix}_rgb.jpg"),
            cv2.cvtColor(frame.rgb, cv2.COLOR_RGB2BGR),
            [cv2.IMWRITE_JPEG_QUALITY, 95]
        )
        
        # Depth as 16-bit PNG (lossless)
        cv2.imwrite(
            str(frame_dir / f"{prefix}_depth.png"),
            frame.depth
        )
```

### 7.2 Playback Backend

```python
# core/camera/playback.py
class PlaybackBackend(CameraBackend):
    """
    Camera backend that plays back recorded sequences.
    Allows re-processing with different settings.
    """
    
    def __init__(self, recording_path: Path):
        self._recording_path = recording_path
        self._metadata = self._load_metadata()
        self._frame_index = 0
        self._frame_count = len(list((recording_path / "frames").glob("*_rgb.jpg")))
        
    def get_frame(self, timeout_ms: int = 5000) -> Optional[CameraFrame]:
        if self._frame_index >= self._frame_count:
            return None
            
        frame_dir = self._recording_path / "frames"
        prefix = f"{self._frame_index:06d}"
        
        rgb = cv2.cvtColor(
            cv2.imread(str(frame_dir / f"{prefix}_rgb.jpg")),
            cv2.COLOR_BGR2RGB
        )
        depth = cv2.imread(
            str(frame_dir / f"{prefix}_depth.png"),
            cv2.IMREAD_UNCHANGED
        )
        
        self._frame_index += 1
        
        return CameraFrame(
            rgb=rgb,
            depth=depth,
            timestamp=self._timestamps[self._frame_index - 1],
            intrinsics=self._metadata.intrinsics
        )
```

---

## Phase 8: Measurement Tools (Week 10)

### 8.1 3D Measurement System

```python
# core/measurement/tools.py
class MeasurementTool:
    """Base class for measurement tools."""
    pass

class PointToPointDistance(MeasurementTool):
    """Measure distance between two 3D points."""
    
    def __init__(self):
        self.point_a: Optional[np.ndarray] = None
        self.point_b: Optional[np.ndarray] = None
        
    def set_point(self, point: np.ndarray, index: int):
        if index == 0:
            self.point_a = point
        else:
            self.point_b = point
            
    @property
    def distance(self) -> Optional[float]:
        if self.point_a is None or self.point_b is None:
            return None
        return np.linalg.norm(self.point_b - self.point_a)

class BoundingBoxMeasurement(MeasurementTool):
    """Compute oriented bounding box dimensions."""
    
    def compute(self, mesh: o3d.geometry.TriangleMesh) -> Dict[str, float]:
        obb = mesh.get_oriented_bounding_box()
        extent = obb.extent
        return {
            "width": extent[0],
            "height": extent[1],
            "depth": extent[2],
            "volume": np.prod(extent)
        }
```

### 8.2 Ray Picking for 3D Selection

```python
# app/controllers/picking_controller.py
class PickingController(QObject):
    """
    Handle 3D point picking via ray casting.
    Used for measurement tool point selection.
    """
    
    pointPicked = Signal(float, float, float)  # x, y, z
    
    def __init__(self, scene_view):
        super().__init__()
        self._scene_view = scene_view
        self._mesh: Optional[o3d.geometry.TriangleMesh] = None
        
    @Slot(float, float)
    def pick(self, screen_x: float, screen_y: float):
        """
        Pick 3D point from screen coordinates.
        """
        # Get ray from camera
        ray_origin, ray_direction = self._get_ray(screen_x, screen_y)
        
        # Ray-mesh intersection using Open3D RaycastingScene
        scene = o3d.t.geometry.RaycastingScene()
        scene.add_triangles(o3d.t.geometry.TriangleMesh.from_legacy(self._mesh))
        
        rays = o3d.core.Tensor(
            [[*ray_origin, *ray_direction]],
            dtype=o3d.core.float32
        )
        
        result = scene.cast_rays(rays)
        
        if result['t_hit'][0].item() != np.inf:
            t = result['t_hit'][0].item()
            hit_point = ray_origin + t * ray_direction
            self.pointPicked.emit(*hit_point)
```

---

## Phase 9: Packaging & Distribution (Weeks 11-12)

### 9.1 AppImage Build

```bash
#!/bin/bash
# scripts/build_appimage.sh

set -e

APP_NAME="NeoScanner"
VERSION=$(python -c "from app import __version__; print(__version__)")

# Create AppDir structure
mkdir -p AppDir/usr/{bin,lib,share/applications,share/icons/hicolor/256x256/apps}

# Install Python and dependencies
python -m pip install . --target AppDir/usr/lib/python3.10/site-packages

# Copy launcher
cp scripts/neoscanner-launcher AppDir/usr/bin/neoscanner
chmod +x AppDir/usr/bin/neoscanner

# Desktop file
cat > AppDir/usr/share/applications/neoscanner.desktop << EOF
[Desktop Entry]
Name=NeoScanner
Exec=neoscanner
Icon=neoscanner
Type=Application
Categories=Graphics;3DGraphics;
EOF

# Icon
cp app/resources/icons/app-icon.png AppDir/usr/share/icons/hicolor/256x256/apps/neoscanner.png

# AppRun
cat > AppDir/AppRun << 'EOF'
#!/bin/bash
HERE="$(dirname "$(readlink -f "${0}")")"
export PATH="${HERE}/usr/bin:${PATH}"
export PYTHONPATH="${HERE}/usr/lib/python3.10/site-packages"
export LD_LIBRARY_PATH="${HERE}/usr/lib:${LD_LIBRARY_PATH}"
exec python -m app.main "$@"
EOF
chmod +x AppDir/AppRun

# Build AppImage
ARCH=x86_64 appimagetool AppDir "${APP_NAME}-${VERSION}-x86_64.AppImage"
```

### 9.2 GitHub Actions CI/CD

```yaml
# .github/workflows/release.yml
name: Release

on:
  push:
    tags:
      - 'v*'

jobs:
  build-linux:
    runs-on: ubuntu-22.04
    steps:
      - uses: actions/checkout@v4
      
      - name: Set up Python
        uses: actions/setup-python@v5
        with:
          python-version: '3.10'
          
      - name: Install dependencies
        run: |
          sudo apt-get update
          sudo apt-get install -y libgl1-mesa-dev libegl1-mesa-dev
          pip install -e ".[dev]"
          
      - name: Run tests
        run: pytest tests/
        
      - name: Build AppImage
        run: |
          chmod +x scripts/build_appimage.sh
          ./scripts/build_appimage.sh
          
      - name: Upload artifact
        uses: actions/upload-artifact@v4
        with:
          name: linux-appimage
          path: "*.AppImage"
          
  release:
    needs: [build-linux]
    runs-on: ubuntu-latest
    steps:
      - name: Download artifacts
        uses: actions/download-artifact@v4
        
      - name: Create Release
        uses: softprops/action-gh-release@v1
        with:
          files: |
            linux-appimage/*.AppImage
          generate_release_notes: true
```

---

## Implementation Priority Matrix

| Component | Priority | Effort | Dependencies |
|-----------|----------|--------|--------------|
| Camera Manager | P0 | Medium | pyrealsense2, depthai |
| TSDF Volume | P0 | High | Open3D |
| Odometry | P0 | Medium | Open3D |
| 3D Viewer | P0 | High | Qt Quick 3D |
| Scan Controller | P0 | Medium | Camera, TSDF, Odometry |
| Project Storage | P1 | Low | Pydantic |
| Export System | P1 | Medium | trimesh |
| Post-Processing | P1 | Medium | Open3D, trimesh |
| Recording/Playback | P2 | Medium | OpenCV |
| Measurements | P2 | Low | Open3D |
| Packaging | P2 | Medium | AppImage tools |

---

## Risk Mitigation

### Technical Risks

1. **GPU Memory Management**
   - Risk: Large scans exhaust GPU memory
   - Mitigation: Implement VoxelBlockGrid chunking, CPU fallback

2. **Tracking Loss**
   - Risk: Fast motion causes pose estimation failure
   - Mitigation: Multi-scale ICP, keyframe-based recovery, user reset option

3. **Qt Quick 3D Performance**
   - Risk: Large meshes slow down rendering
   - Mitigation: LOD system, mesh decimation for preview, frustum culling

4. **Camera Driver Issues**
   - Risk: pyrealsense2/depthai instability
   - Mitigation: Robust error handling, reconnection logic, playback fallback

### Schedule Risks

1. **Open3D API Changes**
   - Risk: Tensor API is relatively new
   - Mitigation: Pin Open3D version, have fallback to legacy API

2. **Qt Quick 3D Learning Curve**
   - Risk: Custom geometry implementation complexity
   - Mitigation: Start with simple point rendering, iterate

---

## Testing Strategy

### Unit Tests
- Camera frame processing
- TSDF integration correctness
- Export format validation
- Project/session persistence

### Integration Tests
- Full scan pipeline with recorded sequences
- Export → re-import verification
- UI controller state management

### Performance Tests
- Frame processing throughput (target: 30 FPS)
- TSDF integration latency (target: < 50ms)
- Mesh extraction time (target: < 5s for 1M vertices)

### Hardware Tests
- RealSense D435/D455 on Ubuntu/Pop!_OS
- OAK-D Pro on Ubuntu/Pop!_OS
- Memory usage under extended scans (30+ minutes)

---

## Next Steps

1. **Immediate (This Week)**
   - Remove mock implementations
   - Implement real RealSense backend with pyrealsense2
   - Set up Open3D TSDF volume integration

2. **Short Term (Weeks 1-2)**
   - Complete camera abstraction layer
   - Implement basic odometry
   - Create Qt Quick 3D point cloud viewer

3. **Medium Term (Weeks 3-4)**
   - Full scan pipeline integration
   - Real-time preview updates
   - Quality monitoring UI

4. **Long Term (Weeks 5+)**
   - Post-processing tools
   - Export system
   - Packaging and release

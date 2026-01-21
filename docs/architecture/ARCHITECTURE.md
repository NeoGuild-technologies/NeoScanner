# NeoScanner Architecture

## Executive Summary

NeoScanner is a modern, project-based 3D capture and reconstruction tool built in Python. The MVP focuses on **RGB video/photo capture → photogrammetry reconstruction → export**. OAK-D Pro support is architected as an optional "AI-augmented" backend that enhances capture quality without being required for core functionality.

## Design Principles

1. **Camera-agnostic pipeline** - Cameras are capture sources, not the app's identity
2. **RGB-first MVP** - Ships without specialized hardware
3. **OAK as plugin** - AI + depth features layer on top, never replace core
4. **Single repo, pure Python** - PySide6/QML for UI, Open3D for 3D processing

---

## System Architecture

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              NeoScanner                                      │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         UI Layer (PySide6 + QML)                     │   │
│  │  ┌──────────┐  ┌──────────────┐  ┌─────────────┐  ┌──────────────┐  │   │
│  │  │ Projects │  │   Capture    │  │ Reconstruct │  │    Review    │  │   │
│  │  │  Screen  │  │    Screen    │  │   Screen    │  │    Screen    │  │   │
│  │  └──────────┘  └──────────────┘  └─────────────┘  └──────────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                      Application Services                            │   │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────────────────────┐ │   │
│  │  │ ProjectMgr   │  │CaptureSession│  │   ReconstructionEngine     │ │   │
│  │  └──────────────┘  └──────────────┘  └────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                    │                                        │
│                                    ▼                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                         Core Modules                                 │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │                    Capture Layer                                │ │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐               │ │   │
│  │  │  │ RgbCapture │  │ VideoFile  │  │ OakCapture │               │ │   │
│  │  │  │  (webcam)  │  │  (import)  │  │ (optional) │               │ │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘               │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │                   AI Services (optional)                        │ │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐               │ │   │
│  │  │  │Segmentation│  │  Tracking  │  │  Guidance  │               │ │   │
│  │  │  │  /Matting  │  │   (ROI)    │  │  Scoring   │               │ │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘               │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │                 Reconstruction Engines                          │ │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐               │ │   │
│  │  │  │Photogramm- │  │   Neural   │  │   Depth    │               │ │   │
│  │  │  │   etry     │  │  Capture   │  │   Fusion   │               │ │   │
│  │  │  │   (MVP)    │  │ (optional) │  │ (OAK req.) │               │ │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘               │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  │                                                                      │   │
│  │  ┌────────────────────────────────────────────────────────────────┐ │   │
│  │  │                   Processing & Export                           │ │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐               │ │   │
│  │  │  │   Cleanup  │  │   Export   │  │  Storage   │               │ │   │
│  │  │  │   Tools    │  │  Formats   │  │  Manager   │               │ │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘               │ │   │
│  │  └────────────────────────────────────────────────────────────────┘ │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Directory Structure

```
NeoScanner/
├── app/                          # GUI Application
│   ├── __init__.py
│   ├── main.py                   # Entry point
│   ├── qml/                      # QML UI files
│   │   ├── main.qml
│   │   ├── components/           # Reusable components
│   │   ├── screens/              # Screen views
│   │   │   ├── ProjectsScreen.qml
│   │   │   ├── CaptureScreen.qml
│   │   │   ├── ReconstructScreen.qml
│   │   │   └── ReviewScreen.qml
│   │   └── themes/
│   │       └── NeoTheme.qml
│   ├── controllers/              # QML-Python bridges
│   │   ├── project_controller.py
│   │   ├── capture_controller.py
│   │   ├── reconstruction_controller.py
│   │   └── review_controller.py
│   └── resources/
│
├── core/                         # Core functionality
│   ├── __init__.py
│   │
│   ├── capture/                  # Capture sources
│   │   ├── __init__.py
│   │   ├── base.py               # Abstract capture source
│   │   ├── webcam.py             # System webcam (OpenCV)
│   │   ├── video_file.py         # Video file import
│   │   ├── image_folder.py       # Image sequence import
│   │   └── oak/                  # OAK-D Pro (optional)
│   │       ├── __init__.py
│   │       ├── device.py         # Device management
│   │       ├── streams.py        # RGB + depth streaming
│   │       └── calibration.py    # Intrinsics/extrinsics
│   │
│   ├── ai/                       # AI services (optional)
│   │   ├── __init__.py
│   │   ├── segmentation.py       # Background removal/matting
│   │   ├── tracking.py           # Object-of-interest tracking
│   │   └── guidance.py           # Capture quality scoring
│   │
│   ├── reconstruction/           # Reconstruction engines
│   │   ├── __init__.py
│   │   ├── base.py               # Abstract engine interface
│   │   ├── photogrammetry/       # MVP engine
│   │   │   ├── __init__.py
│   │   │   ├── keyframe.py       # Keyframe selection
│   │   │   ├── features.py       # Feature extraction/matching
│   │   │   ├── sfm.py            # Structure from Motion
│   │   │   ├── mvs.py            # Multi-View Stereo
│   │   │   └── texturing.py      # Texture mapping
│   │   ├── depth_fusion/         # OAK depth mode (optional)
│   │   │   ├── __init__.py
│   │   │   ├── tsdf.py           # TSDF volume
│   │   │   ├── registration.py   # Frame registration
│   │   │   └── meshing.py        # Mesh extraction
│   │   └── neural/               # Neural capture (future)
│   │       └── __init__.py
│   │
│   ├── processing/               # Post-processing
│   │   ├── __init__.py
│   │   ├── cleanup.py            # Denoise, hole fill, smooth
│   │   ├── decimation.py         # Mesh simplification
│   │   └── crop.py               # Crop/clip tools
│   │
│   └── storage/                  # Data persistence
│       ├── __init__.py
│       ├── project.py            # Project management
│       ├── session.py            # Capture session data
│       └── export.py             # Export handlers
│
├── models/                       # Data models (Pydantic)
│   ├── __init__.py
│   ├── project.py
│   ├── session.py
│   ├── capture.py
│   └── reconstruction.py
│
├── tests/
├── docs/
├── scripts/
└── pyproject.toml
```

---

## Data Model

### Project

```python
class Project(BaseModel):
    id: str
    name: str
    description: str = ""
    created: datetime
    modified: datetime
    path: Path
    
    # Defaults
    default_capture_settings: CaptureSettings
    default_reconstruction_settings: ReconstructionSettings
```

### Session

```python
class Session(BaseModel):
    id: str
    project_id: str
    name: str
    created: datetime
    
    # Capture info
    capture_source: CaptureSourceType  # WEBCAM, VIDEO, IMAGES, OAK
    
    # Raw assets
    raw_assets: RawAssets
    
    # Derived assets
    keyframes: List[Keyframe]
    masks: Optional[List[Mask]]
    sparse_model: Optional[SparseModel]
    dense_model: Optional[DenseModel]
    mesh: Optional[MeshAsset]
    texture: Optional[TextureAsset]
    
    # Exports
    exports: List[ExportRecord]

class RawAssets(BaseModel):
    video_path: Optional[Path]           # For video capture
    image_paths: Optional[List[Path]]    # For image import
    depth_frames: Optional[Path]         # For OAK depth capture
    calibration: Optional[Calibration]   # Camera intrinsics/extrinsics

class CaptureSourceType(str, Enum):
    WEBCAM = "webcam"
    VIDEO_FILE = "video_file"
    IMAGE_FOLDER = "image_folder"
    OAK_RGB = "oak_rgb"
    OAK_RGBD = "oak_rgbd"
```

---

## Capture Layer

### Abstract Interface

```python
# core/capture/base.py
class CaptureSource(ABC):
    """Base class for all capture sources."""
    
    @abstractmethod
    def open(self) -> bool:
        """Open/connect to capture source."""
        pass
    
    @abstractmethod
    def close(self) -> None:
        """Close/disconnect capture source."""
        pass
    
    @abstractmethod
    def get_frame(self) -> Optional[CaptureFrame]:
        """Get next frame."""
        pass
    
    @abstractmethod
    def get_intrinsics(self) -> Optional[CameraIntrinsics]:
        """Get camera intrinsics if available."""
        pass
    
    @property
    @abstractmethod
    def source_type(self) -> CaptureSourceType:
        """Return the source type."""
        pass
    
    @property
    @abstractmethod
    def has_depth(self) -> bool:
        """Whether this source provides depth data."""
        pass

@dataclass
class CaptureFrame:
    rgb: np.ndarray              # HxWx3 RGB
    timestamp: float             # Unix timestamp
    frame_index: int
    depth: Optional[np.ndarray] = None  # HxW depth (OAK only)
    confidence: Optional[np.ndarray] = None  # HxW (OAK only)
```

### RGB Capture Sources (MVP)

```python
# core/capture/webcam.py
class WebcamCapture(CaptureSource):
    """System webcam via OpenCV."""
    
    def __init__(self, device_id: int = 0, resolution: Tuple[int, int] = (1920, 1080)):
        self._device_id = device_id
        self._resolution = resolution
        self._cap: Optional[cv2.VideoCapture] = None
        
    source_type = CaptureSourceType.WEBCAM
    has_depth = False

# core/capture/video_file.py
class VideoFileCapture(CaptureSource):
    """Import from video file."""
    
    def __init__(self, video_path: Path):
        self._path = video_path
        self._cap: Optional[cv2.VideoCapture] = None
        
    source_type = CaptureSourceType.VIDEO_FILE
    has_depth = False

# core/capture/image_folder.py
class ImageFolderCapture(CaptureSource):
    """Import from folder of images."""
    
    def __init__(self, folder_path: Path, extensions: List[str] = None):
        self._path = folder_path
        self._extensions = extensions or [".jpg", ".jpeg", ".png"]
        self._images: List[Path] = []
        
    source_type = CaptureSourceType.IMAGE_FOLDER
    has_depth = False
```

### OAK-D Pro Capture (Optional Plugin)

```python
# core/capture/oak/device.py
class OakDevice:
    """OAK-D Pro device management."""
    
    @staticmethod
    def enumerate() -> List[OakDeviceInfo]:
        """List connected OAK devices."""
        
    def connect(self, device_id: Optional[str] = None) -> bool:
        """Connect to OAK device."""
        
    def get_calibration(self) -> OakCalibration:
        """Read stored calibration from device."""

# core/capture/oak/streams.py
class OakCapture(CaptureSource):
    """OAK-D Pro RGB + optional depth capture."""
    
    def __init__(
        self,
        device: OakDevice,
        enable_depth: bool = False,
        depth_aligned: bool = True,
        depth_preset: str = "HIGH_ACCURACY"
    ):
        self._device = device
        self._enable_depth = enable_depth
        
    @property
    def source_type(self) -> CaptureSourceType:
        return CaptureSourceType.OAK_RGBD if self._enable_depth else CaptureSourceType.OAK_RGB
    
    @property
    def has_depth(self) -> bool:
        return self._enable_depth
```

---

## Reconstruction Engines

### Abstract Interface

```python
# core/reconstruction/base.py
class ReconstructionEngine(ABC):
    """Base class for reconstruction engines."""
    
    @abstractmethod
    def configure(self, settings: ReconstructionSettings) -> None:
        """Configure engine with settings."""
        pass
    
    @abstractmethod
    async def run(
        self,
        session: Session,
        progress_callback: Callable[[float, str], None]
    ) -> ReconstructionResult:
        """Run reconstruction on session data."""
        pass
    
    @abstractmethod
    def cancel(self) -> None:
        """Cancel running reconstruction."""
        pass
    
    @property
    @abstractmethod
    def requires_depth(self) -> bool:
        """Whether this engine requires depth data."""
        pass
```

### Photogrammetry Engine (MVP)

```python
# core/reconstruction/photogrammetry/
class PhotogrammetryEngine(ReconstructionEngine):
    """
    Standard photogrammetry pipeline:
    1. Keyframe selection
    2. Feature extraction (SIFT/ORB)
    3. Feature matching
    4. Structure from Motion (camera poses)
    5. Multi-View Stereo (dense reconstruction)
    6. Mesh generation
    7. Texture mapping (optional)
    """
    
    requires_depth = False
    
    def __init__(self):
        self._keyframe_selector = KeyframeSelector()
        self._feature_extractor = FeatureExtractor()
        self._sfm = StructureFromMotion()
        self._mvs = MultiViewStereo()
        
    async def run(self, session: Session, progress_callback) -> ReconstructionResult:
        # Step 1: Select keyframes
        progress_callback(0.0, "Selecting keyframes...")
        keyframes = self._keyframe_selector.select(session.raw_assets)
        
        # Step 2: Extract features
        progress_callback(0.1, "Extracting features...")
        features = self._feature_extractor.extract(keyframes)
        
        # Step 3: Match features
        progress_callback(0.2, "Matching features...")
        matches = self._feature_extractor.match(features)
        
        # Step 4: Structure from Motion
        progress_callback(0.3, "Computing camera poses...")
        sparse = self._sfm.compute(keyframes, matches)
        
        # Step 5: Dense reconstruction
        progress_callback(0.5, "Dense reconstruction...")
        dense = self._mvs.compute(keyframes, sparse)
        
        # Step 6: Mesh generation
        progress_callback(0.8, "Generating mesh...")
        mesh = self._generate_mesh(dense)
        
        progress_callback(1.0, "Complete")
        return ReconstructionResult(mesh=mesh, sparse=sparse, dense=dense)
```

### Depth Fusion Engine (OAK-D Pro)

```python
# core/reconstruction/depth_fusion/
class DepthFusionEngine(ReconstructionEngine):
    """
    Real-time depth fusion pipeline (requires OAK depth):
    1. Frame registration (ICP/odometry)
    2. TSDF integration
    3. Mesh extraction
    """
    
    requires_depth = True
    
    def __init__(self):
        self._tsdf = TSDFVolume()
        self._registration = FrameRegistration()
```

---

## OAK-D Pro Integration Phases

### Phase OAK-1: Basic Capture + Calibration

**Deliverables:**
- Device discovery and connection
- RGB streaming (works like better webcam)
- Depth streaming (aligned to RGB)
- Calibration reading from device
- Live preview modes: RGB, depth, confidence

**Why this matters:** Makes OAK a first-class capture source without reconstruction dependencies.

### Phase OAK-2: AI-Assisted Capture

**Deliverables:**
1. **Auto-cropping (object-of-interest)**
   - On-device detection/segmentation
   - Auto-frame ROI
   - Background mask generation

2. **Guided scanning UI**
   - Coverage estimate (viewpoint diversity)
   - Blur/shake detection
   - Tracking stability indicator
   - Depth confidence/fill rate

3. **Semantic masks**
   - Feed to photogrammetry for better feature matching
   - Ignore background geometry

4. **Metadata enrichment**
   - Per-frame: ROI, distance estimate, motion hints (IMU)

### Phase OAK-3: Depth-Enhanced Reconstruction

**Mode 1: Fast Point Cloud**
- Real-time colored point cloud from depth+RGB
- Save PLY/PCD with transforms
- Preview in app

**Mode 2: Full Depth Fusion**
- TSDF volume integration
- Frame registration (ICP/hybrid)
- Mesh extraction
- Post-processing pipeline

---

## UI Workflow

### Main Navigation

```
┌─────────────┬────────────────────────────────────────────────────────┐
│             │                                                        │
│  Projects   │                     Main Workspace                     │
│  ─────────  │                                                        │
│  > Project1 │  ┌──────────────────────────────────────────────────┐ │
│    Session1 │  │                                                  │ │
│    Session2 │  │              [Active Screen Content]             │ │
│  > Project2 │  │                                                  │ │
│             │  │   Capture | Reconstruct | Review | Export        │ │
│  ─────────  │  │                                                  │ │
│  + New      │  │                                                  │ │
│  Import     │  └──────────────────────────────────────────────────┘ │
│             │                                                        │
│  ─────────  │                                                        │
│  Device:    │                                                        │
│  [OAK-D]    │                                                        │
│  Connected  │                                                        │
└─────────────┴────────────────────────────────────────────────────────┘
```

### Capture Screen

```
┌──────────────────────────────────────────────────────────────────────┐
│  Capture                                        [Settings] [Start]   │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  ┌────────────────────────────────────────────┐  ┌────────────────┐ │
│  │                                            │  │ Source         │ │
│  │                                            │  │ ○ Webcam       │ │
│  │              Live Preview                  │  │ ○ Video File   │ │
│  │                                            │  │ ○ Images       │ │
│  │                                            │  │ ● OAK-D Pro    │ │
│  │                                            │  │                │ │
│  │                                            │  │ Mode           │ │
│  │                                            │  │ ○ RGB only     │ │
│  │                                            │  │ ● RGB + Depth  │ │
│  └────────────────────────────────────────────┘  │                │ │
│                                                  │ Quality        │ │
│  ┌─────────────────────────────────────────┐    │ Coverage: 45%  │ │
│  │ Guided Overlay (when OAK + AI enabled)  │    │ Sharpness: ██░ │ │
│  │ • Coverage: ████████░░ 80%              │    │ Tracking: Good │ │
│  │ • Stability: Good                       │    │                │ │
│  │ • Rotate left for more coverage         │    │ Frames: 234    │ │
│  └─────────────────────────────────────────┘    │ Duration: 0:45 │ │
│                                                  └────────────────┘ │
└──────────────────────────────────────────────────────────────────────┘
```

### Reconstruct Screen

```
┌──────────────────────────────────────────────────────────────────────┐
│  Reconstruct                                    [Settings] [Run]     │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Engine                                                              │
│  ┌────────────────┐  ┌────────────────┐  ┌────────────────┐        │
│  │ Photogrammetry │  │ Depth Fusion   │  │ Neural Capture │        │
│  │ (Recommended)  │  │ (OAK Required) │  │ (Coming Soon)  │        │
│  │      ✓         │  │                │  │                │        │
│  └────────────────┘  └────────────────┘  └────────────────┘        │
│                                                                      │
│  Quality Preset                                                      │
│  ○ Fast (~2 min)   ● Balanced (~5 min)   ○ High Quality (~15 min)  │
│                                                                      │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │  Progress                                                     │   │
│  │  ████████████████████░░░░░░░░░░░░░░░░░░░░  45%               │   │
│  │                                                               │   │
│  │  Current step: Dense reconstruction                           │   │
│  │  ETA: 3 minutes remaining                                     │   │
│  └──────────────────────────────────────────────────────────────┘   │
│                                                                      │
│  Logs                                                                │
│  > Selected 127 keyframes from 1,234 total frames                   │
│  > Extracted 45,231 features per image (avg)                        │
│  > Found 12,456 valid matches                                       │
│  > SfM: Registered 124/127 cameras                                  │
│  > Running MVS dense reconstruction...                              │
└──────────────────────────────────────────────────────────────────────┘
```

---

## Dependencies

### Core (Required)
```toml
[project.dependencies]
PySide6 = ">=6.6.0"
numpy = ">=1.24.0"
opencv-python = ">=4.8.0"
open3d = ">=0.18.0"
pydantic = ">=2.5.0"
loguru = ">=0.7.0"
trimesh = ">=4.0.0"
platformdirs = ">=4.0.0"
```

### OAK-D Pro (Optional)
```toml
[project.optional-dependencies]
oak = [
    "depthai>=2.24.0",
]
```

### Photogrammetry
```toml
# Feature matching
scipy = ">=1.11.0"

# Alternative: Use COLMAP via subprocess for production quality
# Or OpenMVG/OpenMVS bindings when available
```

---

## Testing Strategy

### Unit Tests
- Capture source frame delivery
- Keyframe selection heuristics
- Feature extraction/matching
- Export format correctness

### Integration Tests
- Full photogrammetry pipeline on test dataset
- OAK device connect/stream/disconnect cycle
- Project/session persistence round-trip

### Hardware Tests (Manual)
- OAK-D Pro on Ubuntu/Pop!_OS
- Various webcams
- Large video file imports

---

## MVP Checklist

- [ ] Project/session management
- [ ] RGB capture (webcam, video import, image import)
- [ ] Keyframe selection
- [ ] Photogrammetry reconstruction
- [ ] 3D viewer (Qt Quick 3D)
- [ ] Basic cleanup tools (crop, decimate)
- [ ] Export (OBJ, GLTF, PLY)
- [ ] Quality report

## Post-MVP (OAK Integration)

- [ ] OAK-1: Device + streaming + calibration
- [ ] OAK-2: AI-assisted capture guidance
- [ ] OAK-3: Depth fusion mode

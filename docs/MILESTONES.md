# NeoScanner MVP Milestone Plan

## Overview

Development is organized into progressive milestones, each delivering usable functionality.

**Target Timeline:** 12-16 weeks for MVP (Milestones 1-4)

---

## Milestone 1: Foundation & Live Preview
**Duration:** 3 weeks  
**Goal:** Basic app shell with live camera preview

### Deliverables

- [ ] **Project scaffolding**
  - PySide6 + QML setup with hot reload
  - Design system implementation (NeoTheme.qml)
  - Basic app window with side navigation shell

- [ ] **Camera backend (RealSense D435)**
  - Device enumeration and connection
  - RGB + Depth streaming at 30 FPS
  - Frame capture with intrinsics

- [ ] **Live Preview screen**
  - RGB/Depth toggle view
  - Real-time point cloud visualization (basic)
  - Device selector dropdown
  - FPS counter and status indicators

- [ ] **Core infrastructure**
  - Logging setup (loguru)
  - Configuration system
  - Error handling patterns

### Success Criteria
- App launches and displays device list
- User can connect to RealSense D435
- Live RGB and depth streams display at 30 FPS
- Point cloud preview renders in real-time

### Technical Tasks
```
[ ] Set up PySide6/QML project structure
[ ] Implement NeoTheme.qml with design tokens
[ ] Create NeoButton, NeoCard, NeoInput components
[ ] Implement RealSenseBackend class
[ ] Create CameraController (Python-QML bridge)
[ ] Build LivePreviewScreen.qml
[ ] Integrate Open3D point cloud viewer (or Qt3D basic)
[ ] Add device connection/disconnection flow
```

---

## Milestone 2: Point Cloud Capture & Export
**Duration:** 3 weeks  
**Goal:** Capture point clouds and export to PLY/XYZ

### Deliverables

- [ ] **Scan session management**
  - Start/stop scan session
  - Frame accumulation into single point cloud
  - Session timer and frame counter

- [ ] **Basic registration**
  - Frame-to-frame ICP alignment
  - Simple drift detection

- [ ] **Point cloud export**
  - PLY format (binary + ASCII)
  - XYZ format
  - PTS format (with intensity)

- [ ] **Project system (basic)**
  - Create/open/save projects
  - Project list on launch screen
  - Session history per project

- [ ] **Quality indicators**
  - Tracking confidence meter
  - Frame drop warnings

### Success Criteria
- User can start a scan session and walk around an object
- Accumulated frames merge into single point cloud
- Export to PLY works with correct scale
- Projects persist between app sessions

### Technical Tasks
```
[ ] Implement basic ICP registration (Open3D)
[ ] Create ScanSessionController
[ ] Build point cloud accumulator
[ ] Implement PLY/XYZ exporters
[ ] Create ProjectManager and storage schema
[ ] Build LaunchScreen.qml with project list
[ ] Add quality meter UI component
[ ] Implement session persistence
```

---

## Milestone 3: Mesh Reconstruction
**Duration:** 3 weeks  
**Goal:** Generate meshes from scans via TSDF fusion

### Deliverables

- [ ] **TSDF Volume Fusion**
  - Real-time frame integration
  - Configurable voxel size
  - Volume bounds (auto or manual)

- [ ] **Mesh extraction**
  - Marching cubes from TSDF
  - Vertex coloring from RGB

- [ ] **Mesh export**
  - OBJ format (with MTL)
  - STL format
  - GLB/GLTF format

- [ ] **Review screen (basic)**
  - 3D mesh viewer with orbit controls
  - Export format selector
  - Basic crop/clip planes

- [ ] **Reconstruction settings**
  - Voxel size slider
  - Depth range controls
  - SDF truncation distance

### Success Criteria
- Scanned object produces watertight mesh
- Mesh has vertex colors from RGB
- Export to OBJ/STL/GLB works in Blender
- User can adjust reconstruction quality

### Technical Tasks
```
[ ] Implement TSDF volume (Open3D ScalableTSDFVolume)
[ ] Create real-time integration pipeline
[ ] Implement marching cubes extraction
[ ] Build mesh exporters (trimesh)
[ ] Create ReviewScreen.qml
[ ] Implement 3D viewer with mouse controls
[ ] Add reconstruction settings panel
[ ] Create export dialog with format options
```

---

## Milestone 4: Post-Processing & Polish
**Duration:** 3-4 weeks  
**Goal:** Cleanup tools, improved UX, stability

### Deliverables

- [ ] **Post-processing tools**
  - Noise filtering (statistical outlier removal)
  - Hole filling
  - Mesh smoothing (Laplacian, Taubin)
  - Decimation (reduce polygon count)

- [ ] **Measurement tools**
  - Point-to-point distance
  - Bounding box dimensions
  - Scale calibration

- [ ] **UX improvements**
  - Guided scan mode ("walk around object" flow)
  - Coverage visualization
  - Drift/tracking quality warnings
  - Undo/redo for processing

- [ ] **Stability & performance**
  - Memory optimization for large scans
  - Crash recovery (auto-save)
  - Progress indicators for long operations

- [ ] **Settings & preferences**
  - Camera configuration panel
  - Default export settings
  - Theme/appearance options

### Success Criteria
- User can clean up noisy scans
- Measurements are accurate to within 1%
- App handles 30+ minute scan sessions
- Guided mode produces consistent quality

### Technical Tasks
```
[ ] Implement statistical outlier filter
[ ] Implement hole filling algorithm
[ ] Add smoothing options (Open3D)
[ ] Create decimation tool (quadric collapse)
[ ] Build measurement tool UI
[ ] Implement guided scan mode with progress
[ ] Add coverage heatmap visualization
[ ] Create settings screen
[ ] Implement auto-save and recovery
[ ] Performance profiling and optimization
```

---

## Milestone 5: OAK-D Support & Recording
**Duration:** 2-3 weeks  
**Goal:** Second camera backend, raw stream recording

### Deliverables

- [ ] **OAK-D Pro backend**
  - Device enumeration
  - Stereo depth + RGB streaming
  - Calibration handling

- [ ] **Raw stream recording**
  - Record RGB-D frames to disk
  - Playback recorded sequences
  - Re-run reconstruction with different settings

- [ ] **Camera abstraction improvements**
  - Seamless backend switching
  - Camera-agnostic settings

### Success Criteria
- OAK-D Pro works identically to RealSense
- Recorded sequences can be replayed
- User can re-process recordings with new settings

### Technical Tasks
```
[ ] Complete OakDBackend implementation
[ ] Create recording file format (frames + metadata)
[ ] Implement playback as MockBackend variant
[ ] Build recording/playback UI
[ ] Add camera backend selector
```

---

## Milestone 6: Packaging & Release
**Duration:** 2 weeks  
**Goal:** Distributable Linux packages

### Deliverables

- [ ] **Linux packaging**
  - AppImage build
  - .deb package
  - Flatpak (optional)

- [ ] **Release automation**
  - GitHub Actions workflow
  - Version bumping
  - Changelog generation
  - Signed checksums

- [ ] **Documentation**
  - User guide
  - Quick start
  - Troubleshooting

### Success Criteria
- User can install via AppImage on Pop!_OS
- Automatic updates notification
- Documentation covers common workflows

### Technical Tasks
```
[ ] Create AppImage build script
[ ] Create .deb build script
[ ] Set up GitHub Actions CI/CD
[ ] Write user documentation
[ ] Create release checklist
```

---

## Future Milestones (Post-MVP)

### Milestone 7: Room/Area Scan Mode
- Larger volume support
- Anchor points for drift reset
- Segment stitching

### Milestone 8: Texture Mapping
- UV unwrapping
- Texture baking from RGB
- Texture export with mesh

### Milestone 9: Windows Support
- Windows build pipeline
- Installer (MSI/NSIS)
- Driver handling

### Milestone 10: Advanced Features
- Gaussian splat capture mode
- AR preview export
- Cloud sync (optional)

---

## Risk Mitigation

| Risk | Mitigation |
|------|------------|
| RealSense driver issues | Early testing on target hardware; mock backend for dev |
| QML performance | Profile early; consider Qt3D vs Open3D viewer |
| Large scan memory | Streaming mesh, out-of-core processing |
| Registration drift | Loop closure detection; user-triggered reset |

## Dependencies

| Component | Library | Version |
|-----------|---------|---------|
| GUI | PySide6 | >= 6.6.0 |
| 3D Processing | Open3D | >= 0.18.0 |
| RealSense | pyrealsense2 | >= 2.54.0 |
| OAK-D | depthai | >= 2.24.0 |
| Mesh I/O | trimesh | >= 4.0.0 |
| Config | pydantic | >= 2.5.0 |

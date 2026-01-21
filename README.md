# NeoScanner

**Modern Desktop 3D Scanning Application**

by NeoGuild Technologies

---

## Overview

NeoScanner is a professional-grade 3D scanning application that transforms RGB video or images into high-quality 3D models using photogrammetry. It features a modern, dark-themed UI built with Qt/QML and supports multiple capture sources including webcams, video files, image sequences, and OAK-D Pro depth cameras.

### Key Features

- **Camera-Agnostic Capture**: Works with any webcam, video file, or image sequence
- **OAK-D Pro Support**: Optional depth + AI features with Luxonis OAK-D cameras
- **Intelligent Keyframe Selection**: Automatic selection of optimal frames for reconstruction
- **Photogrammetry Pipeline**: Structure-from-motion based 3D reconstruction
- **Multi-Format Export**: GLB, PLY, OBJ, STL output formats
- **Modern UI**: Premium dark-mode interface with cyan-blue-violet accent gradients

## Requirements

- **OS**: Linux (Ubuntu 20.04+, Fedora 38+, or equivalent)
- **Python**: 3.10, 3.11, or 3.12 (3.10 recommended for full compatibility)
- **Graphics**: OpenGL 3.3+ capable GPU
- **RAM**: 8GB minimum, 16GB+ recommended
- **Storage**: 2GB for installation, additional space for projects

### Optional Hardware

- **OAK-D Pro**: For RGB+D capture with AI features
- **USB 3.0**: Required for OAK-D cameras

## Quick Start

### 1. Clone the Repository

```bash
git clone https://github.com/neoguild/neoscanner.git
cd neoscanner
```

### 2. Set Up Environment

```bash
# Create virtual environment with Python 3.10
python3.10 -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# Optional: Install OAK-D support
pip install depthai
```

### 3. Run the Application

```bash
./run.sh
```

Or manually:

```bash
source .venv/bin/activate
python -m app.main
```

## Usage

### Workflow

1. **Create Project**: Launch screen → "New Project"
2. **Select Source**: Workspace → Choose webcam, video, or images
3. **Capture**: Start preview → Record frames
4. **Reconstruct**: Click "Reconstruct" to generate 3D model
5. **Export**: Review screen → Export to GLB/PLY/OBJ

### Supported Input Formats

| Source Type | Formats |
|-------------|---------|
| Video | MP4, AVI, MOV, MKV |
| Images | JPG, PNG, BMP |
| Live | Webcam, OAK-D Pro |

### Export Formats

| Format | Description | Use Case |
|--------|-------------|----------|
| GLB | Binary glTF | Web, AR/VR, general purpose |
| PLY | Stanford Polygon | Point clouds, research |
| OBJ | Wavefront | CAD, 3D printing prep |
| STL | Stereolithography | 3D printing |

## Project Structure

```
neoscanner/
├── app/                    # PySide6/QML application
│   ├── main.py            # Entry point
│   ├── controllers/       # Python-QML bridges
│   ├── qml/               # QML UI files
│   └── themes/            # Design tokens
├── core/                   # Core functionality
│   ├── capture/           # Camera-agnostic capture
│   ├── reconstruction/    # 3D reconstruction engines
│   ├── processing/        # Mesh operations
│   └── storage/           # Project persistence
├── models/                 # Pydantic data models
├── docs/                   # Documentation
├── tests/                  # Test suite
└── scripts/               # Build and utility scripts
```

## Development

### Setup Development Environment

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Install pre-commit hooks
pre-commit install
```

### Running Tests

```bash
pytest
```

### Code Quality

```bash
# Format code
black app core models

# Lint
ruff check app core models

# Type check
mypy app core models
```

## Configuration

User data is stored in `~/NeoScanner/`:

```
~/NeoScanner/
├── projects/      # Saved projects and scans
├── logs/          # Application logs
└── config.json    # User preferences
```

## Troubleshooting

### Qt Platform Issues

If you encounter display issues:

```bash
# Force X11 backend
QT_QPA_PLATFORM=xcb ./run.sh

# Force Wayland
QT_QPA_PLATFORM=wayland ./run.sh
```

### Open3D Not Found

Open3D requires Python 3.10-3.12. If using a newer Python:

```bash
# Install Python 3.10 and recreate venv
python3.10 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### OAK-D Not Detected

```bash
# Install udev rules
echo 'SUBSYSTEM=="usb", ATTRS{idVendor}=="03e7", MODE="0666"' | sudo tee /etc/udev/rules.d/80-movidius.rules
sudo udevadm control --reload-rules && sudo udevadm trigger
```

## License

Copyright (c) 2024-2026 NeoGuild Technologies. All Rights Reserved.

This is proprietary software. Unauthorized copying, modification, or distribution is prohibited. See [LICENSE](LICENSE) for details.

For licensing inquiries: licensing@neoguild.tech

## Contact

- **Website**: https://neoguild.tech
- **Email**: support@neoguild.tech
- **Issues**: https://github.com/neoguild/neoscanner/issues

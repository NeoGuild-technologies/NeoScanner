"""
NeoScanner - Main Application Entry Point
by NeoGuild Technologies
"""

import sys
from pathlib import Path

from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtQml import QQmlApplicationEngine
from PySide6.QtQuickControls2 import QQuickStyle
from loguru import logger

from app.controllers import (
    AppController,
    CaptureController,
    ProjectController,
    ReconstructionController,
    ScanningController,
    ExportController,
)
from app.video_provider import VideoFrameController


def configure_logging() -> None:
    """Set up loguru logging."""
    logger.remove()  # Remove default handler
    logger.add(
        sys.stderr,
        format="<green>{time:HH:mm:ss}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan> - <level>{message}</level>",
        level="DEBUG",
    )
    
    # Ensure logs directory exists
    log_dir = Path.home() / "NeoScanner" / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    
    logger.add(
        log_dir / "neoscanner.log",
        rotation="10 MB",
        retention="7 days",
        level="INFO",
    )


def main() -> int:
    """Application entry point."""
    configure_logging()
    logger.info("Starting NeoScanner")
    
    # Create application
    app = QGuiApplication(sys.argv)
    app.setApplicationName("NeoScanner")
    app.setOrganizationName("NeoGuild Technologies")
    app.setOrganizationDomain("neoguild.tech")
    
    # Set application icon
    icon_path = Path(__file__).parent / "resources" / "icons" / "app-icon.svg"
    if icon_path.exists():
        app.setWindowIcon(QIcon(str(icon_path)))
    
    # Use Basic style (we customize via NeoTheme)
    QQuickStyle.setStyle("Basic")
    
    # Create QML engine
    engine = QQmlApplicationEngine()
    
    # Create controllers (Python-QML bridges)
    app_controller = AppController()
    project_controller = ProjectController()
    capture_controller = CaptureController()
    reconstruction_controller = ReconstructionController(project_controller)
    scanning_controller = ScanningController()
    export_controller = ExportController()
    video_controller = VideoFrameController()
    
    # Connect capture controller frames to video controller
    capture_controller.frameReady.connect(video_controller.onRgbFrame)
    capture_controller.depthFrameReady.connect(video_controller.onDepthFrame)
    
    # Connect scanning controller to export controller
    def on_scan_stopped():
        """Transfer mesh/point cloud to export controller when scan stops."""
        mesh = scanning_controller.getMesh()
        pcd = scanning_controller.getPointCloud()
        if mesh is not None:
            export_controller.setMesh(mesh)
        if pcd is not None:
            export_controller.setPointCloud(pcd)
    
    scanning_controller.scanStopped.connect(on_scan_stopped)
    
    # Ensure cleanup on app quit
    app.aboutToQuit.connect(capture_controller.stopCapture)
    app.aboutToQuit.connect(capture_controller.closeSource)
    app.aboutToQuit.connect(scanning_controller.cleanup)
    app.aboutToQuit.connect(export_controller.cleanup)
    
    # Register image providers for video display
    engine.addImageProvider("video", video_controller.rgb_provider)
    engine.addImageProvider("depth", video_controller.depth_provider)
    
    # Expose controllers to QML
    context = engine.rootContext()
    context.setContextProperty("AppController", app_controller)
    context.setContextProperty("ProjectController", project_controller)
    context.setContextProperty("CaptureController", capture_controller)
    context.setContextProperty("ReconstructionController", reconstruction_controller)
    context.setContextProperty("ScanningController", scanning_controller)
    context.setContextProperty("ExportController", export_controller)
    context.setContextProperty("VideoController", video_controller)
    
    # Add QML import paths
    qml_dir = Path(__file__).parent / "qml"
    engine.addImportPath(str(qml_dir))
    
    # Load main QML file
    main_qml = qml_dir / "main.qml"
    engine.load(QUrl.fromLocalFile(str(main_qml)))
    
    if not engine.rootObjects():
        logger.error("Failed to load QML")
        return -1
    
    logger.info("NeoScanner UI loaded successfully")
    
    # Run event loop
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

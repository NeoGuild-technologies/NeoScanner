"""
Video frame provider for QML display.

Provides live camera frames to QML Image elements.
"""

from PySide6.QtCore import QObject, Signal, Slot, Property, QByteArray, QBuffer, QIODevice
from PySide6.QtGui import QImage, QPixmap
from PySide6.QtQuick import QQuickImageProvider
from loguru import logger


class VideoFrameProvider(QQuickImageProvider):
    """
    Provides video frames to QML via image:// URL scheme.
    
    Usage in QML:
        Image {
            source: "image://video/frame"
            cache: false
        }
    
    Call updateFrame() to push new frames.
    """
    
    def __init__(self):
        super().__init__(QQuickImageProvider.ImageType.Image)
        self._current_frame: QImage = QImage()
        self._frame_count = 0
    
    def requestImage(self, id: str, size, requestedSize):
        """Called by QML to get the current frame."""
        if self._current_frame.isNull():
            # Return a placeholder dark image
            img = QImage(640, 480, QImage.Format.Format_RGB888)
            img.fill(0x1a1a2e)
            return img
        
        img = self._current_frame
        
        # Scale if requested
        if requestedSize.width() > 0 and requestedSize.height() > 0:
            img = img.scaled(
                requestedSize.width(), 
                requestedSize.height(),
                aspectMode=1  # KeepAspectRatio
            )
        
        return img
    
    def updateFrame(self, frame: QImage) -> None:
        """Update the current frame (called from capture controller)."""
        self._current_frame = frame.copy()
        self._frame_count += 1
    
    @property
    def frame_count(self) -> int:
        return self._frame_count


class VideoFrameController(QObject):
    """
    Controller that bridges capture frames to QML.
    
    Emits frameUpdated signal to trigger QML Image refresh.
    """
    
    frameUpdated = Signal()
    depthFrameUpdated = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._rgb_provider = VideoFrameProvider()
        self._depth_provider = VideoFrameProvider()
        self._frame_counter = 0
    
    @property
    def rgb_provider(self) -> VideoFrameProvider:
        """Get RGB frame provider for QML engine registration."""
        return self._rgb_provider
    
    @property
    def depth_provider(self) -> VideoFrameProvider:
        """Get depth frame provider for QML engine registration."""
        return self._depth_provider
    
    @Slot(QImage)
    def onRgbFrame(self, frame: QImage) -> None:
        """Receive RGB frame from capture controller."""
        self._rgb_provider.updateFrame(frame)
        self._frame_counter += 1
        self.frameUpdated.emit()
    
    @Slot(QImage)
    def onDepthFrame(self, frame: QImage) -> None:
        """Receive depth frame from capture controller."""
        self._depth_provider.updateFrame(frame)
        self.depthFrameUpdated.emit()
    
    # QML properties
    @Property(int, notify=frameUpdated)
    def frameCounter(self) -> int:
        """Frame counter that increments on each new frame (for QML binding)."""
        return self._frame_counter

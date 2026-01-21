"""
Application-level controller for global state and navigation.
"""

from PySide6.QtCore import QObject, Property, Signal, Slot
from loguru import logger


class AppController(QObject):
    """Main application controller exposed to QML."""
    
    # Signals
    currentScreenChanged = Signal()
    themeChanged = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self._current_screen = "launch"  # "launch", "workspace", "review", "settings"
        self._theme = "dark"
        self._version = "0.1.0"
        
        logger.debug("AppController initialized")
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(str, notify=currentScreenChanged)
    def currentScreen(self) -> str:
        """Current active screen."""
        return self._current_screen
    
    @currentScreen.setter
    def currentScreen(self, value: str) -> None:
        if self._current_screen != value:
            self._current_screen = value
            self.currentScreenChanged.emit()
            logger.info(f"Navigated to screen: {value}")
    
    @Property(str, notify=themeChanged)
    def theme(self) -> str:
        """Current theme (dark/light)."""
        return self._theme
    
    @Property(str, constant=True)
    def version(self) -> str:
        """Application version."""
        return self._version
    
    # -------------------------------------------------------------------------
    # Slots (callable from QML)
    # -------------------------------------------------------------------------
    
    @Slot(str)
    def navigateTo(self, screen: str) -> None:
        """Navigate to a specific screen."""
        valid_screens = ["launch", "workspace", "review", "settings"]
        if screen in valid_screens:
            self.currentScreen = screen
        else:
            logger.warning(f"Invalid screen: {screen}")
    
    @Slot()
    def goBack(self) -> None:
        """Navigate back (context-dependent)."""
        if self._current_screen in ["workspace", "review"]:
            self.currentScreen = "launch"
        elif self._current_screen == "settings":
            # Go back to previous screen (would need history for real impl)
            self.currentScreen = "launch"
    
    @Slot(result=str)
    def getSystemInfo(self) -> str:
        """Get system information for about/debug."""
        import platform
        return f"NeoScanner v{self._version}\nPython {platform.python_version()}\n{platform.system()} {platform.release()}"

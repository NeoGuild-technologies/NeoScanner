"""
3D Mesh Viewer for QML using OpenGL.

Provides a QML-compatible 3D viewer for displaying Open3D meshes
with orbit camera controls.
"""

import numpy as np
import atexit
from typing import Optional, Tuple
from PySide6.QtCore import QObject, Property, Signal, Slot, QSize, QPointF
from PySide6.QtGui import QVector3D, QMatrix4x4, QOpenGLContext
from PySide6.QtQuick import QQuickFramebufferObject
from PySide6.QtOpenGL import QOpenGLFramebufferObject, QOpenGLFramebufferObjectFormat
from loguru import logger

import OpenGL.GL as GL

# Disable OpenGL error checking on exit to prevent crashes
# This is a known issue with PyOpenGL and Qt
import OpenGL
OpenGL.ERROR_ON_COPY = True

try:
    import open3d as o3d
    OPEN3D_AVAILABLE = True
except ImportError:
    OPEN3D_AVAILABLE = False


class MeshRenderer(QQuickFramebufferObject.Renderer):
    """
    OpenGL renderer for mesh visualization.
    
    Renders triangle meshes with vertex colors using basic OpenGL.
    """
    
    def __init__(self):
        super().__init__()
        self._initialized = False
        self._cleanup_requested = False
        
        # Mesh data
        self._vertices: Optional[np.ndarray] = None
        self._normals: Optional[np.ndarray] = None
        self._colors: Optional[np.ndarray] = None
        self._indices: Optional[np.ndarray] = None
        self._vertex_count = 0
        
        # OpenGL objects (initialized to 0, not None, for safer cleanup)
        self._vao = 0
        self._vbo_vertices = 0
        self._vbo_normals = 0
        self._vbo_colors = 0
        self._ebo = 0
        self._shader_program = 0
        
        # Camera state
        self._rotation_x = 30.0
        self._rotation_y = 45.0
        self._distance = 2.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._center = QVector3D(0, 0, 0)
        
        # Viewport
        self._width = 1
        self._height = 1
        
        # Flags
        self._mesh_dirty = False
        self._camera_dirty = True
    
    def createFramebufferObject(self, size: QSize) -> QOpenGLFramebufferObject:
        """Create FBO with depth buffer for 3D rendering."""
        self._width = size.width()
        self._height = size.height()
        self._camera_dirty = True
        
        fmt = QOpenGLFramebufferObjectFormat()
        fmt.setAttachment(QOpenGLFramebufferObject.Attachment.CombinedDepthStencil)
        fmt.setSamples(4)  # MSAA
        
        return QOpenGLFramebufferObject(size, fmt)
    
    def synchronize(self, item: "MeshViewerItem") -> None:
        """Sync state from QML item."""
        # Get mesh data if updated
        if item._mesh_dirty:
            self._vertices = item._vertices
            self._normals = item._normals
            self._colors = item._colors
            self._indices = item._indices
            self._vertex_count = item._vertex_count
            self._center = item._mesh_center
            self._distance = item._initial_distance
            self._mesh_dirty = True
            item._mesh_dirty = False
        
        # Get camera state
        self._rotation_x = item._rotation_x
        self._rotation_y = item._rotation_y
        self._distance = item._distance
        self._pan_x = item._pan_x
        self._pan_y = item._pan_y
        self._camera_dirty = True
    
    def render(self) -> None:
        """Render the mesh."""
        try:
            # Check if context is still valid
            context = QOpenGLContext.currentContext()
            if context is None:
                return
            
            # Handle cleanup request (must be done in render thread)
            if self._cleanup_requested:
                self.cleanup()
                self._cleanup_requested = False
                return
            
            if not self._initialized:
                self._init_gl()
                self._initialized = True
            
            if self._mesh_dirty:
                self._upload_mesh()
                self._mesh_dirty = False
            
            # Clear
            GL.glClearColor(0.1, 0.1, 0.12, 1.0)
            GL.glClear(GL.GL_COLOR_BUFFER_BIT | GL.GL_DEPTH_BUFFER_BIT)
            
            if self._vertex_count == 0 or self._shader_program == 0:
                return
            
            # Enable depth testing
            GL.glEnable(GL.GL_DEPTH_TEST)
            GL.glDepthFunc(GL.GL_LESS)
            
            # Use shader
            GL.glUseProgram(self._shader_program)
            
            # Set matrices
            projection = self._get_projection_matrix()
            view = self._get_view_matrix()
            model = QMatrix4x4()
            
            mvp = projection * view * model
            
            # Upload MVP matrix
            mvp_loc = GL.glGetUniformLocation(self._shader_program, "mvp")
            mvp_data = np.array(mvp.data(), dtype=np.float32)
            GL.glUniformMatrix4fv(mvp_loc, 1, GL.GL_FALSE, mvp_data)
            
            # Upload light direction (from camera)
            light_loc = GL.glGetUniformLocation(self._shader_program, "lightDir")
            GL.glUniform3f(light_loc, 0.3, 0.5, 0.8)
            
            # Draw mesh
            GL.glBindVertexArray(self._vao)
            if self._indices is not None:
                GL.glDrawElements(GL.GL_TRIANGLES, len(self._indices), GL.GL_UNSIGNED_INT, None)
            else:
                GL.glDrawArrays(GL.GL_TRIANGLES, 0, self._vertex_count)
            GL.glBindVertexArray(0)
            
            GL.glDisable(GL.GL_DEPTH_TEST)
        except Exception as e:
            # Silently handle GL errors during shutdown
            logger.debug(f"Render error (may be expected during shutdown): {e}")
    
    def _init_gl(self) -> None:
        """Initialize OpenGL resources."""
        try:
            # Create VAO
            self._vao = GL.glGenVertexArrays(1)
            GL.glBindVertexArray(self._vao)
            
            # Create VBOs
            self._vbo_vertices = GL.glGenBuffers(1)
            self._vbo_normals = GL.glGenBuffers(1)
            self._vbo_colors = GL.glGenBuffers(1)
            self._ebo = GL.glGenBuffers(1)
            
            GL.glBindVertexArray(0)
            
            # Create shader program
            self._shader_program = self._create_shader_program()
            logger.debug(f"OpenGL initialized: VAO={self._vao}, shader={self._shader_program}")
        except Exception as e:
            logger.error(f"Failed to initialize OpenGL: {e}")
    
    def _create_shader_program(self) -> int:
        """Create and compile shader program."""
        vertex_shader_src = """
        #version 330 core
        layout(location = 0) in vec3 aPos;
        layout(location = 1) in vec3 aNormal;
        layout(location = 2) in vec3 aColor;
        
        uniform mat4 mvp;
        
        out vec3 fragNormal;
        out vec3 fragColor;
        
        void main() {
            gl_Position = mvp * vec4(aPos, 1.0);
            fragNormal = aNormal;
            fragColor = aColor;
        }
        """
        
        fragment_shader_src = """
        #version 330 core
        in vec3 fragNormal;
        in vec3 fragColor;
        
        uniform vec3 lightDir;
        
        out vec4 FragColor;
        
        void main() {
            vec3 norm = normalize(fragNormal);
            float diff = max(dot(norm, normalize(lightDir)), 0.0);
            float ambient = 0.3;
            vec3 color = fragColor * (ambient + diff * 0.7);
            FragColor = vec4(color, 1.0);
        }
        """
        
        # Compile vertex shader
        vertex_shader = GL.glCreateShader(GL.GL_VERTEX_SHADER)
        GL.glShaderSource(vertex_shader, vertex_shader_src)
        GL.glCompileShader(vertex_shader)
        
        if not GL.glGetShaderiv(vertex_shader, GL.GL_COMPILE_STATUS):
            error = GL.glGetShaderInfoLog(vertex_shader)
            logger.error(f"Vertex shader compilation failed: {error}")
            return 0
        
        # Compile fragment shader
        fragment_shader = GL.glCreateShader(GL.GL_FRAGMENT_SHADER)
        GL.glShaderSource(fragment_shader, fragment_shader_src)
        GL.glCompileShader(fragment_shader)
        
        if not GL.glGetShaderiv(fragment_shader, GL.GL_COMPILE_STATUS):
            error = GL.glGetShaderInfoLog(fragment_shader)
            logger.error(f"Fragment shader compilation failed: {error}")
            return 0
        
        # Link program
        program = GL.glCreateProgram()
        GL.glAttachShader(program, vertex_shader)
        GL.glAttachShader(program, fragment_shader)
        GL.glLinkProgram(program)
        
        if not GL.glGetProgramiv(program, GL.GL_LINK_STATUS):
            error = GL.glGetProgramInfoLog(program)
            logger.error(f"Shader program linking failed: {error}")
            return 0
        
        # Cleanup
        GL.glDeleteShader(vertex_shader)
        GL.glDeleteShader(fragment_shader)
        
        return program
    
    def _upload_mesh(self) -> None:
        """Upload mesh data to GPU."""
        if self._vertices is None or len(self._vertices) == 0:
            self._vertex_count = 0
            return
        
        try:
            # Check for valid VAO
            if self._vao == 0:
                logger.error("VAO not initialized")
                return
            
            logger.debug(f"Uploading mesh: {self._vertex_count} vertices, "
                        f"{len(self._indices) // 3 if self._indices is not None else 0} triangles")
            
            GL.glBindVertexArray(self._vao)
            
            # Upload vertices
            GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo_vertices)
            GL.glBufferData(GL.GL_ARRAY_BUFFER, self._vertices.nbytes, 
                           self._vertices, GL.GL_STATIC_DRAW)
            GL.glVertexAttribPointer(0, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
            GL.glEnableVertexAttribArray(0)
            
            # Check for GL errors after vertices
            err = GL.glGetError()
            if err != GL.GL_NO_ERROR:
                logger.error(f"OpenGL error after uploading vertices: {err}")
            
            # Upload normals
            if self._normals is not None and len(self._normals) > 0:
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo_normals)
                GL.glBufferData(GL.GL_ARRAY_BUFFER, self._normals.nbytes,
                               self._normals, GL.GL_STATIC_DRAW)
                GL.glVertexAttribPointer(1, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
                GL.glEnableVertexAttribArray(1)
            
            # Upload colors
            if self._colors is not None and len(self._colors) > 0:
                GL.glBindBuffer(GL.GL_ARRAY_BUFFER, self._vbo_colors)
                GL.glBufferData(GL.GL_ARRAY_BUFFER, self._colors.nbytes,
                               self._colors, GL.GL_STATIC_DRAW)
                GL.glVertexAttribPointer(2, 3, GL.GL_FLOAT, GL.GL_FALSE, 0, None)
                GL.glEnableVertexAttribArray(2)
            else:
                # Default gray color
                GL.glVertexAttrib3f(2, 0.7, 0.7, 0.7)
            
            # Upload indices
            if self._indices is not None and len(self._indices) > 0:
                GL.glBindBuffer(GL.GL_ELEMENT_ARRAY_BUFFER, self._ebo)
                GL.glBufferData(GL.GL_ELEMENT_ARRAY_BUFFER, self._indices.nbytes,
                               self._indices, GL.GL_STATIC_DRAW)
            
            GL.glBindVertexArray(0)
            
            # Final error check
            err = GL.glGetError()
            if err != GL.GL_NO_ERROR:
                logger.error(f"OpenGL error after mesh upload: {err}")
            else:
                logger.debug(f"Mesh uploaded successfully")
        except Exception as e:
            logger.error(f"Failed to upload mesh: {e}", exc_info=True)
    
    def _get_projection_matrix(self) -> QMatrix4x4:
        """Get perspective projection matrix."""
        matrix = QMatrix4x4()
        aspect = self._width / max(self._height, 1)
        matrix.perspective(45.0, aspect, 0.01, 100.0)
        return matrix
    
    def _get_view_matrix(self) -> QMatrix4x4:
        """Get view matrix from camera state."""
        matrix = QMatrix4x4()
        
        # Translate back by distance
        matrix.translate(self._pan_x, self._pan_y, -self._distance)
        
        # Rotate around center
        matrix.rotate(self._rotation_x, 1, 0, 0)
        matrix.rotate(self._rotation_y, 0, 1, 0)
        
        # Center on mesh
        matrix.translate(-self._center.x(), -self._center.y(), -self._center.z())
        
        return matrix
    
    def cleanup(self) -> None:
        """Clean up OpenGL resources. Must be called from render thread."""
        if not self._initialized:
            return
        
        try:
            # Delete buffers
            buffers = [self._vbo_vertices, self._vbo_normals, self._vbo_colors, self._ebo]
            valid_buffers = [b for b in buffers if b and b != 0]
            if valid_buffers:
                GL.glDeleteBuffers(len(valid_buffers), valid_buffers)
            
            # Delete VAO
            if self._vao and self._vao != 0:
                GL.glDeleteVertexArrays(1, [self._vao])
            
            # Delete shader program
            if self._shader_program and self._shader_program != 0:
                GL.glDeleteProgram(self._shader_program)
            
            logger.debug("OpenGL resources cleaned up")
        except Exception as e:
            # Ignore cleanup errors during shutdown
            logger.debug(f"OpenGL cleanup (may be expected during shutdown): {e}")
        finally:
            self._initialized = False
            self._vao = 0
            self._vbo_vertices = 0
            self._vbo_normals = 0
            self._vbo_colors = 0
            self._ebo = 0
            self._shader_program = 0


class MeshViewerItem(QQuickFramebufferObject):
    """
    QML Item for 3D mesh viewing.
    
    Usage in QML:
        MeshViewer {
            id: viewer
            anchors.fill: parent
        }
        
        // In JS:
        viewer.loadFromExportController()
    """
    
    # Signals
    meshLoaded = Signal()
    meshCleared = Signal()
    
    def __init__(self, parent=None):
        super().__init__(parent)
        
        # Mesh data (will be synced to renderer)
        self._vertices: Optional[np.ndarray] = None
        self._normals: Optional[np.ndarray] = None
        self._colors: Optional[np.ndarray] = None
        self._indices: Optional[np.ndarray] = None
        self._vertex_count = 0
        self._mesh_center = QVector3D(0, 0, 0)
        self._initial_distance = 2.0
        self._mesh_dirty = False
        
        # Camera state
        self._rotation_x = 30.0
        self._rotation_y = 45.0
        self._distance = 2.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        
        # Mouse interaction
        self._last_mouse_pos = QPointF()
        self._mouse_pressed = False
        self._right_mouse_pressed = False
        
        # Track renderer for cleanup
        self._renderer: Optional[MeshRenderer] = None
        
        # Enable mouse events
        from PySide6.QtCore import Qt
        self.setAcceptedMouseButtons(Qt.MouseButton.LeftButton | Qt.MouseButton.RightButton)
        self.setAcceptHoverEvents(True)
        
        # Force continuous updates when mesh is loaded
        self.setMirrorVertically(True)
    
    def releaseResources(self) -> None:
        """
        Called by Qt before the item is removed from the scene graph.
        This is the proper place to clean up GPU resources.
        """
        logger.debug("MeshViewerItem.releaseResources called")
        # Clear mesh data to prevent renderer from accessing it
        self._vertices = None
        self._normals = None
        self._colors = None
        self._indices = None
        self._vertex_count = 0
        self._mesh_dirty = False
        # Call parent implementation
        super().releaseResources()
    
    def createRenderer(self) -> MeshRenderer:
        """Create the OpenGL renderer."""
        self._renderer = MeshRenderer()
        return self._renderer
    
    # -------------------------------------------------------------------------
    # Properties
    # -------------------------------------------------------------------------
    
    @Property(int, notify=meshLoaded)
    def vertexCount(self) -> int:
        return self._vertex_count
    
    @Property(bool, notify=meshLoaded)
    def hasMesh(self) -> bool:
        return self._vertex_count > 0
    
    # -------------------------------------------------------------------------
    # Slots
    # -------------------------------------------------------------------------
    
    @Slot(result=bool)
    def loadFromExportController(self) -> bool:
        """Load mesh from ExportController."""
        # Import here to avoid circular imports
        from PySide6.QtQml import QQmlEngine
        
        # Get QML context
        context = QQmlEngine.contextForObject(self)
        if context is None:
            logger.error("No QML context found")
            return False
        
        export_controller = context.contextProperty("ExportController")
        if export_controller is None:
            logger.error("ExportController not found in context")
            return False
        
        # Get mesh from controller
        mesh = export_controller._mesh
        if mesh is None:
            logger.warning("No mesh in ExportController")
            return False
        
        return self.loadMesh(mesh)
    
    def loadMesh(self, mesh: "o3d.geometry.TriangleMesh") -> bool:
        """Load an Open3D mesh."""
        if not OPEN3D_AVAILABLE:
            logger.error("Open3D not available")
            return False
        
        try:
            # Check mesh size and simplify if too large for real-time viewing
            num_triangles = len(mesh.triangles)
            MAX_TRIANGLES = 500000  # 500K triangles max for smooth rendering
            
            if num_triangles > MAX_TRIANGLES:
                logger.info(f"Mesh has {num_triangles} triangles, simplifying for viewer...")
                target_triangles = MAX_TRIANGLES
                mesh = mesh.simplify_quadric_decimation(target_triangles)
                logger.info(f"Simplified to {len(mesh.triangles)} triangles")
            
            # Extract vertices
            vertices = np.asarray(mesh.vertices, dtype=np.float32)
            if len(vertices) == 0:
                logger.warning("Mesh has no vertices")
                return False
            
            # Extract triangles as indices
            triangles = np.asarray(mesh.triangles, dtype=np.uint32)
            
            # Compute normals if not present
            if not mesh.has_vertex_normals():
                mesh.compute_vertex_normals()
            normals = np.asarray(mesh.vertex_normals, dtype=np.float32)
            
            # Extract colors
            colors = None
            if mesh.has_vertex_colors():
                colors = np.asarray(mesh.vertex_colors, dtype=np.float32)
            
            # Calculate mesh center and bounds
            min_bound = vertices.min(axis=0)
            max_bound = vertices.max(axis=0)
            center = (min_bound + max_bound) / 2
            size = np.linalg.norm(max_bound - min_bound)
            
            # Set data - ensure contiguous arrays for OpenGL
            self._vertices = np.ascontiguousarray(vertices.flatten(), dtype=np.float32)
            self._normals = np.ascontiguousarray(normals.flatten(), dtype=np.float32) if normals is not None else None
            self._colors = np.ascontiguousarray(colors.flatten(), dtype=np.float32) if colors is not None else None
            self._indices = np.ascontiguousarray(triangles.flatten(), dtype=np.uint32) if len(triangles) > 0 else None
            self._vertex_count = len(vertices)
            self._mesh_center = QVector3D(float(center[0]), float(center[1]), float(center[2]))
            self._initial_distance = float(size * 1.5)
            self._distance = self._initial_distance
            self._mesh_dirty = True
            
            logger.info(f"Loaded mesh: {len(vertices)} vertices, {len(triangles)} triangles")
            
            self.update()
            self.meshLoaded.emit()
            return True
            
        except Exception as e:
            logger.error(f"Failed to load mesh: {e}", exc_info=True)
            return False
    
    @Slot()
    def clearMesh(self) -> None:
        """Clear the current mesh."""
        self._vertices = None
        self._normals = None
        self._colors = None
        self._indices = None
        self._vertex_count = 0
        self._mesh_dirty = True
        self.update()
        self.meshCleared.emit()
    
    @Slot()
    def resetCamera(self) -> None:
        """Reset camera to default position."""
        self._rotation_x = 30.0
        self._rotation_y = 45.0
        self._distance = self._initial_distance
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.update()
    
    @Slot(float, float)
    def rotate(self, dx: float, dy: float) -> None:
        """Rotate camera."""
        self._rotation_y += dx * 0.5
        self._rotation_x += dy * 0.5
        self._rotation_x = max(-90, min(90, self._rotation_x))
        self.update()
    
    @Slot(float, float)
    def pan(self, dx: float, dy: float) -> None:
        """Pan camera."""
        scale = self._distance * 0.002
        self._pan_x += dx * scale
        self._pan_y -= dy * scale
        self.update()
    
    @Slot(float)
    def zoom(self, delta: float) -> None:
        """Zoom camera."""
        self._distance *= (1.0 - delta * 0.001)
        self._distance = max(0.1, min(100, self._distance))
        self.update()
    
    # -------------------------------------------------------------------------
    # Mouse events
    # -------------------------------------------------------------------------
    
    def mousePressEvent(self, event) -> None:
        """Handle mouse press."""
        from PySide6.QtCore import Qt
        self._last_mouse_pos = event.position()
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_pressed = True
        elif event.button() == Qt.MouseButton.RightButton:
            self._right_mouse_pressed = True
        event.accept()
    
    def mouseReleaseEvent(self, event) -> None:
        """Handle mouse release."""
        from PySide6.QtCore import Qt
        if event.button() == Qt.MouseButton.LeftButton:
            self._mouse_pressed = False
        elif event.button() == Qt.MouseButton.RightButton:
            self._right_mouse_pressed = False
        event.accept()
    
    def mouseMoveEvent(self, event) -> None:
        """Handle mouse move."""
        pos = event.position()
        dx = pos.x() - self._last_mouse_pos.x()
        dy = pos.y() - self._last_mouse_pos.y()
        
        if self._mouse_pressed:
            self.rotate(dx, dy)
        elif self._right_mouse_pressed:
            self.pan(dx, dy)
        
        self._last_mouse_pos = pos
        event.accept()
    
    def wheelEvent(self, event) -> None:
        """Handle mouse wheel."""
        delta = event.angleDelta().y()
        self.zoom(delta)
        event.accept()

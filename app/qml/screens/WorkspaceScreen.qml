import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "../themes"
import "../components"

/**
 * Workspace Screen - Capture and scanning workflow
 * 
 * Workflow:
 * 1. Select capture source (webcam, video, images, OAK-D)
 * 2. Live preview and capture frames
 * 3. Review keyframes
 * 4. Start reconstruction
 */
Item {
    id: root
    
    // State
    property int viewModeIndex: 0  // 0=RGB, 1=Depth, 2=Keyframes
    // Use controller properties for recording state
    property bool isRecording: CaptureController.recording
    property int recordedFrameCount: CaptureController.recordedFrameCount
    
    // Auto-open or create session when entering workspace if project is open but no session
    Component.onCompleted: {
        if (ProjectController.hasOpenProject && !ProjectController.hasActiveSession) {
            // Check if there are existing sessions to open
            let sessions = ProjectController.sessions
            if (sessions && sessions.length > 0) {
                console.log("Auto-opening existing session: " + sessions[0].name)
                ProjectController.openSession(sessions[0].id)
            } else {
                console.log("Auto-creating session for project")
                let timestamp = new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")
                ProjectController.createSession("Scan " + timestamp, "")
            }
        }
    }
    
    RowLayout {
        anchors.fill: parent
        spacing: 0
        
        // ---------------------------------------------------------------------
        // Main Content (Preview / Keyframes)
        // ---------------------------------------------------------------------
        
        ColumnLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.margins: NeoTheme.spacing16
            spacing: NeoTheme.spacing16
            
            // Top Bar
            RowLayout {
                Layout.fillWidth: true
                spacing: NeoTheme.spacing16
                
                // Session info
                Column {
                    Layout.fillWidth: true
                    spacing: NeoTheme.spacing4
                    
                    // Project name
                    Text {
                        text: ProjectController.currentProject 
                            ? ProjectController.currentProject.name 
                            : "No Project"
                        font.pixelSize: NeoTheme.fontSizeSection
                        font.weight: Font.Medium
                        color: NeoTheme.textPrimary
                    }
                    
                    // Session + Source info
                    Row {
                        spacing: NeoTheme.spacing8
                        
                        // Session badge
                        Rectangle {
                            height: 20
                            width: sessionLabel.width + NeoTheme.spacing12
                            radius: NeoTheme.radiusSmall
                            color: ProjectController.hasActiveSession ? NeoTheme.accentBlue : NeoTheme.surface1
                            visible: ProjectController.hasOpenProject
                            
                            Text {
                                id: sessionLabel
                                anchors.centerIn: parent
                                text: ProjectController.currentSession 
                                    ? ProjectController.currentSession.name 
                                    : "No Session"
                                font.pixelSize: NeoTheme.fontSizeMicro
                                color: ProjectController.hasActiveSession ? NeoTheme.background0 : NeoTheme.textMuted
                            }
                        }
                        
                        Text {
                            text: "|"
                            font.pixelSize: NeoTheme.fontSizeBodySmall
                            color: NeoTheme.textMuted
                            visible: ProjectController.hasOpenProject
                        }
                        
                        // Capture source status
                        Text {
                            text: {
                                if (CaptureController.hasActiveSource) {
                                    return CaptureController.activeSourceName + 
                                        (CaptureController.hasDepth ? " (RGB+D)" : " (RGB)")
                                }
                                return "No capture source"
                            }
                            font.pixelSize: NeoTheme.fontSizeBodySmall
                            color: CaptureController.hasActiveSource ? NeoTheme.statusSuccess : NeoTheme.textMuted
                        }
                    }
                }
                
                // View toggle
                Row {
                    spacing: NeoTheme.spacing4
                    
                    Repeater {
                        model: ["RGB", "Depth", "Keyframes"]
                        
                        delegate: Rectangle {
                            width: 90
                            height: 32
                            radius: NeoTheme.radiusMedium
                            color: index === viewModeIndex ? NeoTheme.surface1 : "transparent"
                            opacity: (index === 1 && !CaptureController.hasDepth) ? 0.4 : 1.0
                            
                            Text {
                                anchors.centerIn: parent
                                text: modelData
                                font.pixelSize: NeoTheme.fontSizeMicro
                                color: index === viewModeIndex ? NeoTheme.textPrimary : NeoTheme.textMuted
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                enabled: !(index === 1 && !CaptureController.hasDepth)
                                onClicked: viewModeIndex = index
                            }
                        }
                    }
                }
                
                // FPS indicator
                Rectangle {
                    width: 70
                    height: 32
                    radius: NeoTheme.radiusMedium
                    color: NeoTheme.surface0
                    visible: CaptureController.capturing
                    
                    Text {
                        anchors.centerIn: parent
                        text: CaptureController.fps.toFixed(0) + " FPS"
                        font.pixelSize: NeoTheme.fontSizeMicro
                        font.family: "monospace"
                        color: NeoTheme.textSecondary
                    }
                }
            }
            
            // Main Preview Area
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: NeoTheme.radiusLarge
                color: NeoTheme.surface0
                border.width: 1
                border.color: NeoTheme.borderSubtle
                
                Item {
                    anchors.fill: parent
                    anchors.margins: 1
                    
                    // Placeholder when no source
                    Column {
                        anchors.centerIn: parent
                        spacing: NeoTheme.spacing16
                        visible: !CaptureController.hasActiveSource
                        
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 80
                            height: 80
                            radius: 40
                            color: NeoTheme.surface1
                            
                            Text {
                                anchors.centerIn: parent
                                text: "CAM"
                                font.pixelSize: NeoTheme.fontSizeSection
                                font.weight: Font.Bold
                                color: NeoTheme.textMuted
                            }
                        }
                        
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: !ProjectController.hasActiveSession 
                                ? "Create a session to start recording"
                                : "Select a capture source to begin"
                            font.pixelSize: NeoTheme.fontSizeBody
                            color: NeoTheme.textMuted
                        }
                        
                        // Create Session button (shown when no session)
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 180
                            height: 40
                            radius: NeoTheme.radiusMedium
                            visible: ProjectController.hasOpenProject && !ProjectController.hasActiveSession
                            
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                                GradientStop { position: 1.0; color: NeoTheme.accentBlue }
                            }
                            
                            Text {
                                anchors.centerIn: parent
                                text: "New Session"
                                font.pixelSize: NeoTheme.fontSizeBody
                                font.weight: Font.Medium
                                color: NeoTheme.background0
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    // Create a new session with timestamp name
                                    let timestamp = new Date().toISOString().slice(0, 19).replace(/[T:]/g, "-")
                                    ProjectController.createSession("Session " + timestamp, "")
                                }
                            }
                        }
                    }
                    
                    // Preview with source selected
                    Column {
                        anchors.centerIn: parent
                        spacing: NeoTheme.spacing16
                        visible: CaptureController.hasActiveSource && !CaptureController.capturing
                        
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Source: " + CaptureController.activeSourceName
                            font.pixelSize: NeoTheme.fontSizeBody
                            color: NeoTheme.textSecondary
                        }
                        
                        Rectangle {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: 160
                            height: 40
                            radius: NeoTheme.radiusMedium
                            
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                                GradientStop { position: 1.0; color: NeoTheme.accentBlue }
                            }
                            
                            Text {
                                anchors.centerIn: parent
                                text: "Start Preview"
                                font.pixelSize: NeoTheme.fontSizeBody
                                font.weight: Font.Medium
                                color: NeoTheme.background0
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: CaptureController.startCapture()
                            }
                        }
                    }
                    
                    // Live video preview
                    Rectangle {
                        anchors.fill: parent
                        color: "#1a1a2e"
                        visible: CaptureController.capturing
                        
                        // RGB Video Feed
                        Image {
                            id: videoFeed
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectFit
                            visible: viewModeIndex === 0
                            cache: false
                            // Reload image when frame counter changes
                            source: "image://video/frame?" + VideoController.frameCounter
                        }
                        
                        // Depth Video Feed
                        Image {
                            id: depthFeed
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectFit
                            visible: viewModeIndex === 1
                            cache: false
                            source: "image://depth/frame?" + VideoController.frameCounter
                        }
                        
                        // Keyframes view placeholder
                        Text {
                            anchors.centerIn: parent
                            visible: viewModeIndex === 2
                            text: "Keyframes: " + ReconstructionController.keyframeCount
                            font.pixelSize: NeoTheme.fontSizeTitle
                            color: NeoTheme.textMuted
                        }
                        
                        // Capture indicator overlay
                        Rectangle {
                            anchors.top: parent.top
                            anchors.right: parent.right
                            anchors.margins: NeoTheme.spacing16
                            width: 100
                            height: 32
                            radius: NeoTheme.radiusMedium
                            color: isRecording ? NeoTheme.statusError : NeoTheme.surface1
                            
                            Row {
                                anchors.centerIn: parent
                                spacing: NeoTheme.spacing8
                                
                                Rectangle {
                                    width: 8
                                    height: 8
                                    radius: 4
                                    color: isRecording ? NeoTheme.textPrimary : NeoTheme.statusSuccess
                                    
                                    SequentialAnimation on opacity {
                                        running: isRecording
                                        loops: Animation.Infinite
                                        NumberAnimation { to: 0.3; duration: 500 }
                                        NumberAnimation { to: 1.0; duration: 500 }
                                    }
                                }
                                
                                Text {
                                    text: isRecording ? "REC " + recordedFrameCount : "LIVE"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    font.weight: Font.Medium
                                    color: NeoTheme.textPrimary
                                }
                            }
                        }
                    }
                }
            }
            
            // Bottom Controls
            RowLayout {
                Layout.fillWidth: true
                spacing: NeoTheme.spacing16
                
                Rectangle {
                    Layout.fillWidth: true
                    height: 60
                    radius: NeoTheme.radiusMedium
                    color: NeoTheme.surface0
                    
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: NeoTheme.spacing12
                        spacing: NeoTheme.spacing16
                        
                        // Stop preview button
                        Rectangle {
                            width: 100
                            height: 36
                            radius: NeoTheme.radiusMedium
                            color: NeoTheme.surface1
                            visible: CaptureController.capturing
                            
                            Text {
                                anchors.centerIn: parent
                                text: "Stop"
                                font.pixelSize: NeoTheme.fontSizeBody
                                color: NeoTheme.textSecondary
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    CaptureController.stopCapture()
                                }
                            }
                        }
                        
                        Item { Layout.fillWidth: true }
                        
                        // Frame count
                        Text {
                            text: recordedFrameCount + " frames recorded"
                            font.pixelSize: NeoTheme.fontSizeBodySmall
                            color: NeoTheme.textMuted
                            visible: recordedFrameCount > 0 || isRecording
                        }
                        
                        // Record/Stop Recording button
                        Rectangle {
                            width: 160
                            height: 36
                            radius: NeoTheme.radiusMedium
                            enabled: CaptureController.capturing && ProjectController.hasActiveSession
                            opacity: enabled ? 1.0 : 0.5
                            
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: isRecording ? NeoTheme.statusError : NeoTheme.accentCyan }
                                GradientStop { position: 0.5; color: isRecording ? NeoTheme.statusError : NeoTheme.accentBlue }
                                GradientStop { position: 1.0; color: isRecording ? NeoTheme.statusError : NeoTheme.accentViolet }
                            }
                            
                            Text {
                                anchors.centerIn: parent
                                text: isRecording ? "Stop Recording" : "Start Recording"
                                font.pixelSize: NeoTheme.fontSizeBody
                                font.weight: Font.Medium
                                color: NeoTheme.background0
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: parent.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                enabled: parent.enabled
                                onClicked: {
                                    console.log("=== Record button clicked ===")
                                    console.log("  isRecording=" + isRecording)
                                    console.log("  hasSession=" + ProjectController.hasActiveSession)
                                    console.log("  capturing=" + CaptureController.capturing)
                                    console.log("  currentSession=" + JSON.stringify(ProjectController.currentSession))
                                    if (isRecording) {
                                        CaptureController.stopRecording()
                                        // Analyze captured frames after stop
                                        let rawPath = ProjectController.getCurrentSessionRawPath()
                                        if (rawPath && recordedFrameCount > 0) {
                                            ReconstructionController.analyzeFrames(rawPath, 5, 50)
                                        }
                                    } else {
                                        let rawPath = ProjectController.getCurrentSessionRawPath()
                                        console.log("  rawPath=" + rawPath)
                                        if (rawPath) {
                                            console.log("  Calling CaptureController.startRecording()")
                                            CaptureController.startRecording(rawPath)
                                        } else {
                                            console.warn("No session raw path available for recording - create a session first")
                                        }
                                    }
                                }
                            }
                        }
                        
                        // Reconstruct button
                        Rectangle {
                            width: 140
                            height: 36
                            radius: NeoTheme.radiusMedium
                            visible: ReconstructionController.keyframeCount >= 3
                            enabled: !ReconstructionController.isReconstructing
                            opacity: enabled ? 1.0 : 0.5
                            
                            gradient: Gradient {
                                orientation: Gradient.Horizontal
                                GradientStop { position: 0.0; color: NeoTheme.statusSuccess }
                                GradientStop { position: 1.0; color: NeoTheme.accentCyan }
                            }
                            
                            Text {
                                anchors.centerIn: parent
                                text: "Reconstruct"
                                font.pixelSize: NeoTheme.fontSizeBody
                                font.weight: Font.Medium
                                color: NeoTheme.background0
                            }
                            
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: ReconstructionController.startReconstruction("medium")
                            }
                        }
                    }
                }
            }
        }
        
        // ---------------------------------------------------------------------
        // Right Panel (Stats Only)
        // ---------------------------------------------------------------------
        
        Rectangle {
            Layout.fillHeight: true
            Layout.preferredWidth: 280
            color: NeoTheme.background1
            
            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 1
                color: NeoTheme.divider
            }
            
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: NeoTheme.spacing16
                spacing: NeoTheme.spacing16
                
                // OAK-D Status
                Text {
                    text: "OAK-D CAMERA"
                    font.pixelSize: NeoTheme.fontSizeMicro
                    font.weight: Font.Medium
                    font.letterSpacing: NeoTheme.letterSpacingWider
                    color: NeoTheme.textMuted
                }
                
                Rectangle {
                    Layout.fillWidth: true
                    height: 60
                    radius: NeoTheme.radiusMedium
                    color: CaptureController.hasActiveSource ? NeoTheme.accentBlue : NeoTheme.surface0
                    
                    Row {
                        anchors.centerIn: parent
                        spacing: NeoTheme.spacing12
                        
                        Rectangle {
                            width: 12
                            height: 12
                            radius: 6
                            color: CaptureController.hasActiveSource ? NeoTheme.statusSuccess : NeoTheme.statusError
                        }
                        
                        Text {
                            text: CaptureController.hasActiveSource 
                                ? CaptureController.activeSourceName 
                                : "Not Connected"
                            font.pixelSize: NeoTheme.fontSizeBody
                            font.weight: Font.Medium
                            color: CaptureController.hasActiveSource ? NeoTheme.background0 : NeoTheme.textMuted
                        }
                    }
                }
                
                // Divider
                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: NeoTheme.divider
                }
                
                // Stats Section
                Text {
                    text: "CAPTURE STATS"
                    font.pixelSize: NeoTheme.fontSizeMicro
                    font.weight: Font.Medium
                    font.letterSpacing: NeoTheme.letterSpacingWider
                    color: NeoTheme.textMuted
                }
                
                // Stats Grid
                GridLayout {
                    Layout.fillWidth: true
                    columns: 2
                    columnSpacing: NeoTheme.spacing8
                    rowSpacing: NeoTheme.spacing8
                    
                    Repeater {
                        model: [
                            { label: "Recorded", value: recordedFrameCount.toString() },
                            { label: "FPS", value: CaptureController.capturing ? CaptureController.fps.toFixed(0) : "-" },
                            { label: "Keys", value: ReconstructionController.keyframeCount.toString() },
                            { label: "Status", value: isRecording ? "REC" : (CaptureController.capturing ? "Live" : "Ready") }
                        ]
                        
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            height: 56
                            radius: NeoTheme.radiusSmall
                            color: NeoTheme.surface0
                            
                            Column {
                                anchors.centerIn: parent
                                spacing: 4
                                
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: modelData.value
                                    font.pixelSize: NeoTheme.fontSizeSection
                                    font.weight: Font.Medium
                                    color: NeoTheme.textPrimary
                                }
                                Text {
                                    anchors.horizontalCenter: parent.horizontalCenter
                                    text: modelData.label
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                        }
                    }
                }
                
                Item { Layout.fillHeight: true }
                
                // Progress indicator (when reconstructing)
                Rectangle {
                    Layout.fillWidth: true
                    height: 80
                    radius: NeoTheme.radiusMedium
                    color: NeoTheme.surface0
                    visible: ReconstructionController.isReconstructing
                    
                    Column {
                        anchors.centerIn: parent
                        spacing: NeoTheme.spacing8
                        
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: ReconstructionController.progress.message || "Processing..."
                            font.pixelSize: NeoTheme.fontSizeBodySmall
                            color: NeoTheme.textSecondary
                        }
                        
                        Rectangle {
                            width: 180
                            height: 6
                            radius: 3
                            color: NeoTheme.surface1
                            
                            Rectangle {
                                width: parent.width * (ReconstructionController.progress.overallProgress || 0)
                                height: parent.height
                                radius: 3
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                                    GradientStop { position: 1.0; color: NeoTheme.accentViolet }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    
    // Signal handlers
    Connections {
        target: ReconstructionController
        
        function onReconstructionFinished(result) {
            if (result.success) {
                console.log("Reconstruction complete!")
                AppController.navigateTo("review")
            }
        }
    }
}

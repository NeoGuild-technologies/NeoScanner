import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "../themes"
import "../components"

/**
 * Review Screen - View and export reconstructed 3D models
 */
Item {
    id: root
    
    // State
    property int exportFormatIndex: 0
    property bool includeTexture: true
    property string currentMeshPath: ""
    property var meshStats: ({})
    
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: NeoTheme.spacing24
        spacing: NeoTheme.spacing24
        
        // Header
        RowLayout {
            Layout.fillWidth: true
            spacing: NeoTheme.spacing16
            
            // Back button
            Rectangle {
                width: 36
                height: 36
                radius: NeoTheme.radiusMedium
                color: backMouse.containsMouse ? NeoTheme.surface0 : "transparent"
                
                Text {
                    anchors.centerIn: parent
                    text: "<"
                    font.pixelSize: NeoTheme.fontSizeSection
                    color: NeoTheme.textSecondary
                }
                
                MouseArea {
                    id: backMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: AppController.navigateTo("workspace")
                }
            }
            
            Column {
                Layout.fillWidth: true
                spacing: NeoTheme.spacing4
                
                Text {
                    text: ProjectController.currentSession 
                        ? ProjectController.currentSession.name + " - Review"
                        : "Scan Review"
                    font.pixelSize: NeoTheme.fontSizeTitle
                    font.weight: Font.SemiBold
                    color: NeoTheme.textPrimary
                }
                Text {
                    text: currentMeshPath ? "Model loaded" : "No model loaded"
                    font.pixelSize: NeoTheme.fontSizeBody
                    color: currentMeshPath ? NeoTheme.statusSuccess : NeoTheme.textMuted
                }
            }
            
            // Export button
            Rectangle {
                width: 120
                height: 40
                radius: NeoTheme.radiusMedium
                enabled: currentMeshPath !== ""
                opacity: enabled ? 1.0 : 0.5
                
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                    GradientStop { position: 0.5; color: NeoTheme.accentBlue }
                    GradientStop { position: 1.0; color: NeoTheme.accentViolet }
                }
                
                Text {
                    anchors.centerIn: parent
                    text: "Export"
                    font.pixelSize: NeoTheme.fontSizeBody
                    font.weight: Font.Medium
                    color: NeoTheme.background0
                }
                
                MouseArea {
                    anchors.fill: parent
                    cursorShape: parent.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: if (parent.enabled) exportDialog.open()
                }
            }
        }
        
        // Main content
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: NeoTheme.spacing16
            
            // 3D Viewer
            Rectangle {
                Layout.fillWidth: true
                Layout.fillHeight: true
                radius: NeoTheme.radiusLarge
                color: NeoTheme.surface0
                border.width: 1
                border.color: NeoTheme.borderSubtle
                
                // Placeholder when no model
                Column {
                    anchors.centerIn: parent
                    spacing: NeoTheme.spacing16
                    visible: !currentMeshPath
                    
                    Rectangle {
                        anchors.horizontalCenter: parent.horizontalCenter
                        width: 100
                        height: 100
                        radius: NeoTheme.radiusLarge
                        color: NeoTheme.surface1
                        
                        Text {
                            anchors.centerIn: parent
                            text: "3D"
                            font.pixelSize: NeoTheme.fontSizeTitle
                            font.weight: Font.Bold
                            color: NeoTheme.textMuted
                        }
                    }
                    
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "No model loaded"
                        font.pixelSize: NeoTheme.fontSizeBody
                        color: NeoTheme.textMuted
                    }
                    
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: "Complete a reconstruction in Workspace"
                        font.pixelSize: NeoTheme.fontSizeBodySmall
                        color: NeoTheme.textDisabled
                    }
                }
                
                // 3D viewer placeholder when model loaded
                Rectangle {
                    anchors.fill: parent
                    anchors.margins: 1
                    radius: NeoTheme.radiusLarge
                    color: "#1a1a2e"
                    visible: currentMeshPath !== ""
                    
                    Text {
                        anchors.centerIn: parent
                        text: "[3D Model Viewer]\n" + (meshStats.vertices || 0) + " vertices\n" + (meshStats.triangles || 0) + " faces"
                        font.pixelSize: NeoTheme.fontSizeSection
                        color: NeoTheme.textMuted
                        horizontalAlignment: Text.AlignHCenter
                    }
                    
                    // Viewer controls overlay
                    Row {
                        anchors.bottom: parent.bottom
                        anchors.horizontalCenter: parent.horizontalCenter
                        anchors.bottomMargin: NeoTheme.spacing16
                        spacing: NeoTheme.spacing8
                        
                        Repeater {
                            model: ["Rotate", "Pan", "Zoom", "Reset"]
                            
                            delegate: Rectangle {
                                width: 70
                                height: 32
                                radius: NeoTheme.radiusMedium
                                color: NeoTheme.surface1
                                opacity: 0.9
                                
                                Text {
                                    anchors.centerIn: parent
                                    text: modelData
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textSecondary
                                }
                                
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: console.log("Viewer: " + modelData)
                                }
                            }
                        }
                    }
                }
            }
            
            // Right panel - Model info & tools
            Rectangle {
                Layout.fillHeight: true
                Layout.preferredWidth: 280
                radius: NeoTheme.radiusLarge
                color: NeoTheme.surface0
                border.width: 1
                border.color: NeoTheme.borderSubtle
                
                ScrollView {
                    anchors.fill: parent
                    anchors.margins: NeoTheme.paddingCard
                    clip: true
                    
                    ColumnLayout {
                        width: parent.width
                        spacing: NeoTheme.spacing16
                        
                        // Model Stats
                        Text {
                            text: "MODEL INFO"
                            font.pixelSize: NeoTheme.fontSizeMicro
                            font.weight: Font.Medium
                            font.letterSpacing: NeoTheme.letterSpacingWider
                            color: NeoTheme.textMuted
                        }
                        
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 2
                            columnSpacing: NeoTheme.spacing8
                            rowSpacing: NeoTheme.spacing8
                            
                            Repeater {
                                model: [
                                    { label: "Vertices", value: meshStats.vertices || "0" },
                                    { label: "Faces", value: meshStats.triangles || "0" },
                                    { label: "Watertight", value: meshStats.is_watertight ? "Yes" : "No" },
                                    { label: "Has Texture", value: meshStats.has_vertex_colors ? "Yes" : "No" }
                                ]
                                
                                delegate: Rectangle {
                                    Layout.fillWidth: true
                                    height: 48
                                    radius: NeoTheme.radiusSmall
                                    color: NeoTheme.surface1
                                    
                                    Column {
                                        anchors.centerIn: parent
                                        spacing: 2
                                        
                                        Text {
                                            anchors.horizontalCenter: parent.horizontalCenter
                                            text: modelData.value.toString()
                                            font.pixelSize: NeoTheme.fontSizeBody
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
                        
                        Rectangle {
                            Layout.fillWidth: true
                            height: 1
                            color: NeoTheme.divider
                        }
                        
                        Text {
                            text: "PROCESSING"
                            font.pixelSize: NeoTheme.fontSizeMicro
                            font.weight: Font.Medium
                            font.letterSpacing: NeoTheme.letterSpacingWider
                            color: NeoTheme.textMuted
                        }
                        
                        // Processing tools
                        Repeater {
                            model: [
                                { name: "Clean Mesh", desc: "Remove degenerate faces", action: "clean" },
                                { name: "Smooth", desc: "Laplacian smoothing", action: "smooth" },
                                { name: "Simplify", desc: "Reduce polygon count", action: "simplify" },
                                { name: "Fill Holes", desc: "Close gaps in mesh", action: "fill" }
                            ]
                            
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                height: 56
                                radius: NeoTheme.radiusMedium
                                color: toolMouse.containsMouse ? NeoTheme.surface1 : "transparent"
                                border.width: 1
                                border.color: NeoTheme.borderSubtle
                                enabled: currentMeshPath !== ""
                                opacity: enabled ? 1.0 : 0.5
                                
                                ColumnLayout {
                                    anchors.fill: parent
                                    anchors.margins: NeoTheme.spacing12
                                    spacing: NeoTheme.spacing4
                                    
                                    Text {
                                        text: modelData.name
                                        font.pixelSize: NeoTheme.fontSizeBody
                                        color: NeoTheme.textPrimary
                                    }
                                    Text {
                                        text: modelData.desc
                                        font.pixelSize: NeoTheme.fontSizeMicro
                                        color: NeoTheme.textMuted
                                    }
                                }
                                
                                MouseArea {
                                    id: toolMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: parent.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                    onClicked: if (parent.enabled) applyTool(modelData.action)
                                }
                            }
                        }
                        
                        Rectangle {
                            Layout.fillWidth: true
                            height: 1
                            color: NeoTheme.divider
                        }
                        
                        // Quick export buttons
                        Text {
                            text: "QUICK EXPORT"
                            font.pixelSize: NeoTheme.fontSizeMicro
                            font.weight: Font.Medium
                            font.letterSpacing: NeoTheme.letterSpacingWider
                            color: NeoTheme.textMuted
                        }
                        
                        GridLayout {
                            Layout.fillWidth: true
                            columns: 3
                            columnSpacing: NeoTheme.spacing8
                            rowSpacing: NeoTheme.spacing8
                            
                            Repeater {
                                model: ["GLB", "PLY", "OBJ"]
                                
                                delegate: Rectangle {
                                    Layout.fillWidth: true
                                    height: 36
                                    radius: NeoTheme.radiusMedium
                                    color: exportMouse.containsMouse ? NeoTheme.accentBlue : NeoTheme.surface1
                                    enabled: currentMeshPath !== ""
                                    opacity: enabled ? 1.0 : 0.5
                                    
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData
                                        font.pixelSize: NeoTheme.fontSizeBodySmall
                                        font.weight: Font.Medium
                                        color: exportMouse.containsMouse ? NeoTheme.background0 : NeoTheme.textSecondary
                                    }
                                    
                                    MouseArea {
                                        id: exportMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: parent.enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                                        onClicked: if (parent.enabled) quickExport(modelData.toLowerCase())
                                    }
                                }
                            }
                        }
                        
                        Item { Layout.fillHeight: true }
                    }
                }
            }
        }
    }
    
    // Export Dialog
    Dialog {
        id: exportDialog
        anchors.centerIn: parent
        width: 420
        modal: true
        title: "Export Model"
        
        background: Rectangle {
            color: NeoTheme.surface1
            radius: NeoTheme.radiusLarge
            border.width: 1
            border.color: NeoTheme.borderMedium
        }
        
        contentItem: ColumnLayout {
            spacing: NeoTheme.spacing16
            
            Text {
                text: "Export Format"
                font.pixelSize: NeoTheme.fontSizeBody
                color: NeoTheme.textSecondary
            }
            
            GridLayout {
                Layout.fillWidth: true
                columns: 3
                columnSpacing: NeoTheme.spacing8
                rowSpacing: NeoTheme.spacing8
                
                Repeater {
                    model: ["GLB", "PLY", "OBJ", "STL", "GLTF"]
                    
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 40
                        radius: NeoTheme.radiusMedium
                        color: exportFormatIndex === index ? NeoTheme.accentBlue : NeoTheme.surface0
                        border.width: 1
                        border.color: exportFormatIndex === index ? NeoTheme.accentCyan : NeoTheme.borderSubtle
                        
                        Text {
                            anchors.centerIn: parent
                            text: modelData
                            font.pixelSize: NeoTheme.fontSizeBody
                            font.weight: exportFormatIndex === index ? Font.Medium : Font.Normal
                            color: exportFormatIndex === index ? NeoTheme.background0 : NeoTheme.textSecondary
                        }
                        
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: exportFormatIndex = index
                        }
                    }
                }
            }
            
            Rectangle {
                Layout.fillWidth: true
                height: 1
                color: NeoTheme.divider
            }
            
            // Options
            Column {
                Layout.fillWidth: true
                spacing: NeoTheme.spacing12
                
                Row {
                    spacing: NeoTheme.spacing8
                    
                    Rectangle {
                        width: 40
                        height: 24
                        radius: 12
                        color: includeTexture ? NeoTheme.accentCyan : NeoTheme.surface0
                        border.width: 1
                        border.color: NeoTheme.borderSubtle
                        
                        Rectangle {
                            x: includeTexture ? parent.width - width - 2 : 2
                            y: 2
                            width: 20
                            height: 20
                            radius: 10
                            color: NeoTheme.textPrimary
                            
                            Behavior on x {
                                NumberAnimation { duration: NeoTheme.durationFast }
                            }
                        }
                        
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: includeTexture = !includeTexture
                        }
                    }
                    
                    Text {
                        text: "Include vertex colors"
                        font.pixelSize: NeoTheme.fontSizeBody
                        color: NeoTheme.textSecondary
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
            }
        }
        
        footer: RowLayout {
            spacing: NeoTheme.spacing12
            
            Item { Layout.fillWidth: true }
            
            Button {
                text: "Cancel"
                onClicked: exportDialog.close()
                
                background: Rectangle {
                    color: NeoTheme.surface0
                    radius: NeoTheme.radiusMedium
                    implicitWidth: 100
                    implicitHeight: 36
                }
                contentItem: Text {
                    text: parent.text
                    font.pixelSize: NeoTheme.fontSizeBody
                    color: NeoTheme.textSecondary
                    horizontalAlignment: Text.AlignHCenter
                }
            }
            
            Button {
                text: "Export"
                onClicked: {
                    let formats = ["glb", "ply", "obj", "stl", "gltf"]
                    let format = formats[exportFormatIndex]
                    let outputPath = currentMeshPath.replace(/\.[^/.]+$/, "." + format)
                    ReconstructionController.exportModel(currentMeshPath, outputPath, false)
                    exportDialog.close()
                }
                
                background: Rectangle {
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                        GradientStop { position: 1.0; color: NeoTheme.accentBlue }
                    }
                    radius: NeoTheme.radiusMedium
                    implicitWidth: 100
                    implicitHeight: 36
                }
                contentItem: Text {
                    text: parent.text
                    font.pixelSize: NeoTheme.fontSizeBody
                    font.weight: Font.Medium
                    color: NeoTheme.background0
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }
    }
    
    // Functions
    function applyTool(action) {
        console.log("Applying tool: " + action)
        // TODO: Call processing functions via controller
    }
    
    function quickExport(format) {
        if (!currentMeshPath) return
        let outputPath = currentMeshPath.replace(/\.[^/.]+$/, "." + format)
        ReconstructionController.exportModel(currentMeshPath, outputPath, false)
    }
    
    // Load model when session has reconstruction
    Component.onCompleted: {
        loadModelFromSession()
    }
    
    function loadModelFromSession() {
        if (ProjectController.currentSession && ProjectController.currentSession.hasReconstruction) {
            // Try to load mesh from session output
            let outputPath = ProjectController.get_current_session_output_path()
            if (outputPath) {
                currentMeshPath = outputPath + "/mesh.ply"
                // TODO: Load mesh stats
            }
        }
    }
    
    Connections {
        target: ProjectController
        
        function onCurrentSessionChanged() {
            loadModelFromSession()
        }
    }
    
    Connections {
        target: ReconstructionController
        
        function onExportFinished(result) {
            if (result.success) {
                console.log("Export complete: " + result.outputPath)
            } else {
                console.log("Export failed: " + result.errorMessage)
            }
        }
    }
}

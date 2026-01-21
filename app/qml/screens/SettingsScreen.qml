import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "../themes"
import "../components"

/**
 * Settings Screen - App configuration
 */
Item {
    id: root
    
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: NeoTheme.spacing24
        spacing: NeoTheme.spacing24
        
        // Header
        Column {
            Layout.fillWidth: true
            spacing: NeoTheme.spacing4
            
            Text {
                text: "Settings"
                font.pixelSize: NeoTheme.fontSizeTitle
                font.weight: Font.SemiBold
                color: NeoTheme.textPrimary
            }
            Text {
                text: "Configure NeoScanner preferences"
                font.pixelSize: NeoTheme.fontSizeBody
                color: NeoTheme.textMuted
            }
        }
        
        // Settings content
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            
            ColumnLayout {
                width: Math.min(parent.width, 600)
                spacing: NeoTheme.spacing24
                
                // Camera Settings Section
                Rectangle {
                    Layout.fillWidth: true
                    radius: NeoTheme.radiusLarge
                    color: NeoTheme.surface0
                    implicitHeight: cameraSettingsLayout.implicitHeight + NeoTheme.paddingCard * 2
                    
                    ColumnLayout {
                        id: cameraSettingsLayout
                        anchors.fill: parent
                        anchors.margins: NeoTheme.paddingCard
                        spacing: NeoTheme.spacing16
                        
                        Text {
                            text: "Camera"
                            font.pixelSize: NeoTheme.fontSizeSection
                            font.weight: Font.Medium
                            color: NeoTheme.textPrimary
                        }
                        
                        // Resolution
                        RowLayout {
                            Layout.fillWidth: true
                            
                            Column {
                                Layout.fillWidth: true
                                spacing: NeoTheme.spacing4
                                
                                Text {
                                    text: "Resolution"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Text {
                                    text: "Camera capture resolution"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            Rectangle {
                                width: 140
                                height: 36
                                radius: NeoTheme.radiusMedium
                                color: NeoTheme.surface1
                                
                                Text {
                                    anchors.centerIn: parent
                                    text: "1280 x 720"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    color: NeoTheme.textSecondary
                                }
                            }
                        }
                        
                        Rectangle { Layout.fillWidth: true; height: 1; color: NeoTheme.divider }
                        
                        // Frame rate
                        RowLayout {
                            Layout.fillWidth: true
                            
                            Column {
                                Layout.fillWidth: true
                                spacing: NeoTheme.spacing4
                                
                                Text {
                                    text: "Frame Rate"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Text {
                                    text: "Capture frames per second"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            Rectangle {
                                width: 100
                                height: 36
                                radius: NeoTheme.radiusMedium
                                color: NeoTheme.surface1
                                
                                Text {
                                    anchors.centerIn: parent
                                    text: "30 FPS"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    color: NeoTheme.textSecondary
                                }
                            }
                        }
                        
                        Rectangle { Layout.fillWidth: true; height: 1; color: NeoTheme.divider }
                        
                        // IR Emitter toggle
                        RowLayout {
                            Layout.fillWidth: true
                            
                            Column {
                                Layout.fillWidth: true
                                spacing: NeoTheme.spacing4
                                
                                Text {
                                    text: "IR Emitter"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Text {
                                    text: "Enable infrared projector (RealSense)"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            Rectangle {
                                width: 48
                                height: 28
                                radius: 14
                                color: irEnabled ? NeoTheme.accentCyan : NeoTheme.surface1
                                border.width: 1
                                border.color: NeoTheme.borderSubtle
                                
                                Rectangle {
                                    x: irEnabled ? parent.width - width - 3 : 3
                                    y: 3
                                    width: 22
                                    height: 22
                                    radius: 11
                                    color: NeoTheme.textPrimary
                                    
                                    Behavior on x {
                                        NumberAnimation { duration: NeoTheme.durationFast }
                                    }
                                }
                                
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: irEnabled = !irEnabled
                                }
                            }
                        }
                    }
                }
                
                // Reconstruction Settings Section
                Rectangle {
                    Layout.fillWidth: true
                    radius: NeoTheme.radiusLarge
                    color: NeoTheme.surface0
                    implicitHeight: reconstructionLayout.implicitHeight + NeoTheme.paddingCard * 2
                    
                    ColumnLayout {
                        id: reconstructionLayout
                        anchors.fill: parent
                        anchors.margins: NeoTheme.paddingCard
                        spacing: NeoTheme.spacing16
                        
                        Text {
                            text: "Reconstruction"
                            font.pixelSize: NeoTheme.fontSizeSection
                            font.weight: Font.Medium
                            color: NeoTheme.textPrimary
                        }
                        
                        // Voxel size
                        Column {
                            Layout.fillWidth: true
                            spacing: NeoTheme.spacing8
                            
                            RowLayout {
                                width: parent.width
                                
                                Text {
                                    text: "Voxel Size"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: voxelSize.toFixed(3) + " m"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    font.family: "monospace"
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            // Slider
                            Rectangle {
                                width: parent.width
                                height: 8
                                radius: 4
                                color: NeoTheme.surface1
                                
                                Rectangle {
                                    width: parent.width * ((voxelSize - 0.002) / (0.02 - 0.002))
                                    height: parent.height
                                    radius: 4
                                    gradient: Gradient {
                                        orientation: Gradient.Horizontal
                                        GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                                        GradientStop { position: 1.0; color: NeoTheme.accentBlue }
                                    }
                                }
                                
                                MouseArea {
                                    anchors.fill: parent
                                    onPositionChanged: {
                                        var ratio = Math.max(0, Math.min(1, mouse.x / width))
                                        voxelSize = 0.002 + ratio * (0.02 - 0.002)
                                    }
                                    onPressed: {
                                        var ratio = Math.max(0, Math.min(1, mouse.x / width))
                                        voxelSize = 0.002 + ratio * (0.02 - 0.002)
                                    }
                                }
                            }
                            
                            Text {
                                text: "Smaller = more detail, larger file size"
                                font.pixelSize: NeoTheme.fontSizeMicro
                                color: NeoTheme.textMuted
                            }
                        }
                        
                        Rectangle { Layout.fillWidth: true; height: 1; color: NeoTheme.divider }
                        
                        // Depth range
                        Column {
                            Layout.fillWidth: true
                            spacing: NeoTheme.spacing8
                            
                            RowLayout {
                                width: parent.width
                                
                                Text {
                                    text: "Depth Range"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Item { Layout.fillWidth: true }
                                Text {
                                    text: "0.1 - 4.0 m"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    font.family: "monospace"
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            Text {
                                text: "Points outside this range are ignored"
                                font.pixelSize: NeoTheme.fontSizeMicro
                                color: NeoTheme.textMuted
                            }
                        }
                    }
                }
                
                // Export Settings Section
                Rectangle {
                    Layout.fillWidth: true
                    radius: NeoTheme.radiusLarge
                    color: NeoTheme.surface0
                    implicitHeight: exportLayout.implicitHeight + NeoTheme.paddingCard * 2
                    
                    ColumnLayout {
                        id: exportLayout
                        anchors.fill: parent
                        anchors.margins: NeoTheme.paddingCard
                        spacing: NeoTheme.spacing16
                        
                        Text {
                            text: "Export"
                            font.pixelSize: NeoTheme.fontSizeSection
                            font.weight: Font.Medium
                            color: NeoTheme.textPrimary
                        }
                        
                        // Default format
                        RowLayout {
                            Layout.fillWidth: true
                            
                            Column {
                                Layout.fillWidth: true
                                spacing: NeoTheme.spacing4
                                
                                Text {
                                    text: "Default Format"
                                    font.pixelSize: NeoTheme.fontSizeBody
                                    color: NeoTheme.textSecondary
                                }
                                Text {
                                    text: "Preferred export file format"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                            
                            Rectangle {
                                width: 100
                                height: 36
                                radius: NeoTheme.radiusMedium
                                color: NeoTheme.surface1
                                
                                Text {
                                    anchors.centerIn: parent
                                    text: "GLB"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    color: NeoTheme.textSecondary
                                }
                            }
                        }
                    }
                }
                
                // About Section
                Rectangle {
                    Layout.fillWidth: true
                    radius: NeoTheme.radiusLarge
                    color: NeoTheme.surface0
                    implicitHeight: aboutLayout.implicitHeight + NeoTheme.paddingCard * 2
                    
                    ColumnLayout {
                        id: aboutLayout
                        anchors.fill: parent
                        anchors.margins: NeoTheme.paddingCard
                        spacing: NeoTheme.spacing16
                        
                        Text {
                            text: "About"
                            font.pixelSize: NeoTheme.fontSizeSection
                            font.weight: Font.Medium
                            color: NeoTheme.textPrimary
                        }
                        
                        Row {
                            spacing: NeoTheme.spacing16
                            
                            // Logo
                            Rectangle {
                                width: 48
                                height: 48
                                radius: 12
                                gradient: Gradient {
                                    orientation: Gradient.Horizontal
                                    GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                                    GradientStop { position: 1.0; color: NeoTheme.accentViolet }
                                }
                                
                                Text {
                                    anchors.centerIn: parent
                                    text: "N"
                                    font.pixelSize: 24
                                    font.weight: Font.Bold
                                    color: NeoTheme.background0
                                }
                            }
                            
                            Column {
                                spacing: NeoTheme.spacing4
                                
                                Text {
                                    text: "NeoScanner"
                                    font.pixelSize: NeoTheme.fontSizeSection
                                    font.weight: Font.Medium
                                    color: NeoTheme.textPrimary
                                }
                                Text {
                                    text: "Version " + AppController.version
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    color: NeoTheme.textMuted
                                }
                                Text {
                                    text: "by NeoGuild Technologies"
                                    font.pixelSize: NeoTheme.fontSizeBodySmall
                                    color: NeoTheme.textMuted
                                }
                            }
                        }
                    }
                }
                
                // Spacer
                Item { Layout.preferredHeight: NeoTheme.spacing32 }
            }
        }
    }
    
    // State
    property bool irEnabled: true
    property real voxelSize: 0.005
}

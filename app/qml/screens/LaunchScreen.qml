import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "../themes"
import "../components"

/**
 * Launch Screen - Projects list and quick actions
 */
Item {
    id: root
    
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: NeoTheme.spacing24
        spacing: NeoTheme.spacing24
        
        // Header
        RowLayout {
            Layout.fillWidth: true
            spacing: NeoTheme.spacing16
            
            Column {
                Layout.fillWidth: true
                spacing: NeoTheme.spacing4
                
                Text {
                    text: "Projects"
                    font.pixelSize: NeoTheme.fontSizeTitle
                    font.weight: Font.SemiBold
                    color: NeoTheme.textPrimary
                }
                Text {
                    text: ProjectController.projects.length + " projects"
                    font.pixelSize: NeoTheme.fontSizeBody
                    color: NeoTheme.textMuted
                }
            }
            
            // Search (placeholder)
            Rectangle {
                width: 240
                height: 40
                radius: NeoTheme.radiusMedium
                color: NeoTheme.surface0
                border.width: 1
                border.color: NeoTheme.borderSubtle
                
                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: NeoTheme.spacing12
                    anchors.rightMargin: NeoTheme.spacing12
                    spacing: NeoTheme.spacing8
                    
                    Text {
                        text: "Search projects..."
                        font.pixelSize: NeoTheme.fontSizeBody
                        color: NeoTheme.textMuted
                    }
                }
            }
            
            // New Project Button
            Rectangle {
                width: 140
                height: 40
                radius: NeoTheme.radiusMedium
                
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0.0; color: NeoTheme.accentCyan }
                    GradientStop { position: 0.5; color: NeoTheme.accentBlue }
                    GradientStop { position: 1.0; color: NeoTheme.accentViolet }
                }
                
                Text {
                    anchors.centerIn: parent
                    text: "+ New Project"
                    font.pixelSize: NeoTheme.fontSizeBody
                    font.weight: Font.Medium
                    color: NeoTheme.background0
                }
                
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: newProjectDialog.open()
                }
            }
        }
        
        // Projects Grid
        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            
            GridLayout {
                width: parent.width
                columns: 3
                columnSpacing: NeoTheme.spacing16
                rowSpacing: NeoTheme.spacing16
                
                Repeater {
                    model: ProjectController.projects
                    
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 160
                        radius: NeoTheme.radiusLarge
                        color: NeoTheme.surface0
                        border.width: 1
                        border.color: mouseArea.containsMouse ? NeoTheme.borderMedium : NeoTheme.borderSubtle
                        
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: NeoTheme.paddingCard
                            spacing: NeoTheme.spacing12
                            
                            // Project name
                            Text {
                                Layout.fillWidth: true
                                text: modelData.name || "Untitled"
                                font.pixelSize: NeoTheme.fontSizeSection
                                font.weight: Font.Medium
                                color: NeoTheme.textPrimary
                                elide: Text.ElideRight
                            }
                            
                            // Description
                            Text {
                                Layout.fillWidth: true
                                Layout.fillHeight: true
                                text: modelData.description || "No description"
                                font.pixelSize: NeoTheme.fontSizeBodySmall
                                color: NeoTheme.textMuted
                                wrapMode: Text.WordWrap
                                elide: Text.ElideRight
                                maximumLineCount: 2
                            }
                            
                            // Footer
                            RowLayout {
                                Layout.fillWidth: true
                                spacing: NeoTheme.spacing16
                                
                                Text {
                                    text: (modelData.sessionCount || 0) + " scans"
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                                
                                Item { Layout.fillWidth: true }
                                
                                Text {
                                    text: formatDate(modelData.modified)
                                    font.pixelSize: NeoTheme.fontSizeMicro
                                    color: NeoTheme.textMuted
                                }
                            }
                        }
                        
                        MouseArea {
                            id: mouseArea
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                ProjectController.openProject(modelData.id)
                                AppController.navigateTo("workspace")
                            }
                        }
                        
                        Behavior on border.color {
                            ColorAnimation { duration: NeoTheme.durationFast }
                        }
                    }
                }
                
                // Empty state
                Item {
                    Layout.columnSpan: 3
                    Layout.fillWidth: true
                    Layout.preferredHeight: 200
                    visible: ProjectController.projects.length === 0
                    
                    Column {
                        anchors.centerIn: parent
                        spacing: NeoTheme.spacing16
                        
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "No projects yet"
                            font.pixelSize: NeoTheme.fontSizeSection
                            color: NeoTheme.textSecondary
                        }
                        
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: "Create your first project to start scanning"
                            font.pixelSize: NeoTheme.fontSizeBody
                            color: NeoTheme.textMuted
                        }
                    }
                }
            }
        }
    }
    
    // New Project Dialog
    Dialog {
        id: newProjectDialog
        anchors.centerIn: parent
        width: 400
        modal: true
        title: "New Project"
        
        background: Rectangle {
            color: NeoTheme.surface1
            radius: NeoTheme.radiusLarge
            border.width: 1
            border.color: NeoTheme.borderMedium
        }
        
        contentItem: ColumnLayout {
            spacing: NeoTheme.spacing16
            
            Text {
                text: "Project Name"
                font.pixelSize: NeoTheme.fontSizeBody
                color: NeoTheme.textSecondary
            }
            
            TextField {
                id: projectNameInput
                Layout.fillWidth: true
                placeholderText: "My Scan Project"
                
                background: Rectangle {
                    color: NeoTheme.surface0
                    radius: NeoTheme.radiusMedium
                    border.width: projectNameInput.focus ? 2 : 1
                    border.color: projectNameInput.focus ? NeoTheme.accentCyan : NeoTheme.borderSubtle
                }
                
                color: NeoTheme.textPrimary
                font.pixelSize: NeoTheme.fontSizeBody
            }
            
            Text {
                text: "Description (optional)"
                font.pixelSize: NeoTheme.fontSizeBody
                color: NeoTheme.textSecondary
            }
            
            TextField {
                id: projectDescInput
                Layout.fillWidth: true
                placeholderText: "Describe your project..."
                
                background: Rectangle {
                    color: NeoTheme.surface0
                    radius: NeoTheme.radiusMedium
                    border.width: projectDescInput.focus ? 2 : 1
                    border.color: projectDescInput.focus ? NeoTheme.accentCyan : NeoTheme.borderSubtle
                }
                
                color: NeoTheme.textPrimary
                font.pixelSize: NeoTheme.fontSizeBody
            }
        }
        
        footer: RowLayout {
            spacing: NeoTheme.spacing12
            
            Item { Layout.fillWidth: true }
            
            Button {
                text: "Cancel"
                onClicked: newProjectDialog.close()
                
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
                text: "Create"
                enabled: projectNameInput.text.length > 0
                onClicked: {
                    ProjectController.createProject(projectNameInput.text, projectDescInput.text)
                    projectNameInput.text = ""
                    projectDescInput.text = ""
                    newProjectDialog.close()
                }
                
                background: Rectangle {
                    color: parent.enabled ? NeoTheme.accentBlue : NeoTheme.surface0
                    radius: NeoTheme.radiusMedium
                    implicitWidth: 100
                    implicitHeight: 36
                }
                contentItem: Text {
                    text: parent.text
                    font.pixelSize: NeoTheme.fontSizeBody
                    font.weight: Font.Medium
                    color: parent.enabled ? NeoTheme.background0 : NeoTheme.textDisabled
                    horizontalAlignment: Text.AlignHCenter
                }
            }
        }
    }
    
    // Helper function
    function formatDate(isoString) {
        if (!isoString) return ""
        var date = new Date(isoString)
        var now = new Date()
        var diff = now - date
        
        if (diff < 86400000) return "Today"
        if (diff < 172800000) return "Yesterday"
        
        return date.toLocaleDateString()
    }
}

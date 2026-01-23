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
                    font.weight: NeoTheme.fontWeightSemiBold
                    color: NeoTheme.textPrimary
                }
                Text {
                    text: (ProjectController.projects ? ProjectController.projects.length : 0) + " projects"
                    font.pixelSize: NeoTheme.fontSizeBody
                    color: NeoTheme.textMuted
                }
            }
            
            SearchInput {
                placeholderText: "Search projects..."
            }
            
            PrimaryButton {
                text: "New Project"
                iconName: "plus"
                onClicked: newProjectDialog.open()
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
                        id: card
                        Layout.fillWidth: true
                        Layout.preferredHeight: 180
                        radius: NeoTheme.radiusLarge
                        color: NeoTheme.withAlpha(NeoTheme.surface0, 0.75)
                        border.width: 1
                        border.color: mouseArea.containsMouse ? NeoTheme.borderMedium : NeoTheme.borderSubtle
                        
                        // Note: DropShadow effect removed for Qt6 compatibility
                        
                        // Inner glow for hover (simplified - no glow effect)
                        Rectangle {
                            anchors.fill: parent
                            radius: parent.radius
                            color: "transparent"
                            border.color: NeoTheme.accentCyan
                            border.width: 1
                            opacity: mouseArea.containsMouse ? 0.4 : 0
                            
                            Behavior on opacity {
                                NumberAnimation { duration: NeoTheme.durationNormal }
                            }
                        }
                        
                        ColumnLayout {
                            anchors.fill: parent
                            anchors.margins: NeoTheme.paddingCard
                            spacing: NeoTheme.spacing12
                            
                            // Project name
                            Text {
                                Layout.fillWidth: true
                                text: modelData.name || "Untitled"
                                font.pixelSize: NeoTheme.fontSizeSection
                                font.weight: NeoTheme.fontWeightMedium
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
                    visible: ProjectController.projects && ProjectController.projects.length === 0
                    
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
                    border.width: projectNameInput.activeFocus ? 2 : 1
                    border.color: projectNameInput.activeFocus ? NeoTheme.accentCyan : NeoTheme.borderSubtle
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
                    border.width: projectDescInput.activeFocus ? 2 : 1
                    border.color: projectDescInput.activeFocus ? NeoTheme.accentCyan : NeoTheme.borderSubtle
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
            
            PrimaryButton {
                text: "Create"
                width: 100
                enabled: projectNameInput.text.length > 0
                onClicked: {
                    ProjectController.createProject(projectNameInput.text, projectDescInput.text)
                    projectNameInput.text = ""
                    projectDescInput.text = ""
                    newProjectDialog.close()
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

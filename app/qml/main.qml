import QtQuick 2.15
import QtQuick.Window 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "themes"
import "screens"
import "components"

/**
 * NeoScanner Main Application Window
 * by NeoGuild Technologies
 */
ApplicationWindow {
    id: mainWindow
    
    width: 1440
    height: 900
    minimumWidth: 1024
    minimumHeight: 700
    visible: true
    title: "NeoScanner"
    color: NeoTheme.background0
    
    FontLoader {
        id: fontAwesome
        source: "https://cdn.jsdelivr.net/npm/font-awesome@4.7.0/fonts/fontawesome-webfont.ttf"
    }
    
    // -------------------------------------------------------------------------
    // Application State
    // -------------------------------------------------------------------------
    
    property string currentScreen: AppController.currentScreen
    
    // -------------------------------------------------------------------------
    // Main Layout
    // -------------------------------------------------------------------------
    
    RowLayout {
        anchors.fill: parent
        spacing: 0
        
        // ---------------------------------------------------------------------
        // Side Navigation
        // ---------------------------------------------------------------------
        
        Rectangle {
            id: sideNav
            Layout.fillHeight: true
            Layout.preferredWidth: NeoTheme.sideNavWidth
            color: NeoTheme.background1
            
            // Subtle right border
            Rectangle {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 1
                color: NeoTheme.divider
            }
            
            ColumnLayout {
                anchors.fill: parent
                anchors.margins: NeoTheme.spacing16
                spacing: NeoTheme.spacing8
                
                // Logo / Brand
                NavHeader {}
                
                // Divider
                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: NeoTheme.divider
                }
                
                // Navigation Items
                Repeater {
                    model: [
                        { label: "Projects", icon: "folder", screen: "launch" },
                        { label: "Workspace", icon: "camera", screen: "workspace" },
                        { label: "Review", icon: "cube", screen: "review" }
                    ]
                    
                    delegate: NeoNavItem {
                        Layout.fillWidth: true
                        text: modelData.label
                        iconName: modelData.icon
                        selected: currentScreen === modelData.screen
                        onClicked: AppController.navigateTo(modelData.screen)
                    }
                }
                
                // Spacer
                Item { Layout.fillHeight: true }
                
                // Bottom section
                Rectangle {
                    Layout.fillWidth: true
                    height: 1
                    color: NeoTheme.divider
                }
                
                // Settings
                NeoNavItem {
                    Layout.fillWidth: true
                    text: "Settings"
                    iconName: "settings"
                    selected: currentScreen === "settings"
                    onClicked: AppController.navigateTo("settings")
                }
                
                // Status indicator
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48
                    radius: NeoTheme.radiusMedium
                    color: NeoTheme.surface0
                    
                    RowLayout {
                        anchors.fill: parent
                        anchors.margins: NeoTheme.spacing12
                        spacing: NeoTheme.spacing8
                        
                        Rectangle {
                            width: 8
                            height: 8
                            radius: 4
                            color: CaptureController.hasActiveSource ? NeoTheme.statusSuccess : NeoTheme.textMuted
                        }
                        
                        Text {
                            Layout.fillWidth: true
                            text: CaptureController.hasActiveSource ? "Source Ready" : "No Source"
                            font.pixelSize: NeoTheme.fontSizeMicro
                            color: NeoTheme.textSecondary
                            elide: Text.ElideRight
                        }
                    }
                }
            }
        }
        
        // ---------------------------------------------------------------------
        // Main Content Area
        // ---------------------------------------------------------------------
        
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: NeoTheme.background0
            
            // Screen Stack
            StackLayout {
                anchors.fill: parent
                currentIndex: {
                    switch (currentScreen) {
                        case "launch": return 0;
                        case "workspace": return 1;
                        case "review": return 2;
                        case "settings": return 3;
                        default: return 0;
                    }
                }
                
                // Launch Screen
                LaunchScreen {
                    id: launchScreen
                }
                
                // Workspace Screen
                WorkspaceScreen {
                    id: workspaceScreen
                }
                
                // Review Screen
                ReviewScreen {
                    id: reviewScreen
                }
                
                // Settings Screen
                SettingsScreen {
                    id: settingsScreen
                }
            }
        }
    }
    
    // -------------------------------------------------------------------------
    // Initialization
    // -------------------------------------------------------------------------
    
    Component.onCompleted: {
        console.log("NeoScanner UI loaded")
        ProjectController.refreshProjects()
        CaptureController.refreshSources()
    }
}

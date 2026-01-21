import QtQuick 2.15
import QtQuick.Layouts 1.15

import "../themes"

/**
 * Navigation item for side panel
 */
Rectangle {
    id: root
    
    // Properties
    property string text: ""
    property string iconName: ""
    property bool selected: false
    
    // Signals
    signal clicked()
    
    // Size
    height: NeoTheme.sideNavItemHeight
    radius: NeoTheme.radiusMedium
    
    // Background color with hover/selected states
    color: {
        if (selected) return NeoTheme.surface1
        if (mouseArea.containsMouse) return NeoTheme.surface0
        return "transparent"
    }
    
    // Selected glow bar on left
    Rectangle {
        visible: selected
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: NeoTheme.sideNavGlowBarWidth
        height: parent.height - 16
        radius: 2
        
        gradient: Gradient {
            GradientStop { position: 0.0; color: NeoTheme.accentCyan }
            GradientStop { position: 1.0; color: NeoTheme.accentBlue }
        }
    }
    
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: NeoTheme.spacing16
        anchors.rightMargin: NeoTheme.spacing16
        spacing: NeoTheme.spacing12
        
        // Icon placeholder (using text for now)
        Rectangle {
            width: NeoTheme.sideNavIconSize
            height: NeoTheme.sideNavIconSize
            radius: 4
            color: "transparent"
            border.width: 1.5
            border.color: selected ? NeoTheme.accentCyan : NeoTheme.textMuted
            
            Text {
                anchors.centerIn: parent
                text: {
                    switch (iconName) {
                        case "folder": return "F"
                        case "camera": return "C"
                        case "cube": return "3"
                        case "settings": return "S"
                        default: return "?"
                    }
                }
                font.pixelSize: 10
                font.weight: Font.Medium
                color: selected ? NeoTheme.accentCyan : NeoTheme.textMuted
            }
        }
        
        // Label
        Text {
            Layout.fillWidth: true
            text: root.text
            font.pixelSize: NeoTheme.fontSizeBody
            font.weight: selected ? Font.Medium : Font.Normal
            color: selected ? NeoTheme.textPrimary : NeoTheme.textSecondary
        }
    }
    
    // Click handling
    MouseArea {
        id: mouseArea
        anchors.fill: parent
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: root.clicked()
    }
    
    // Animations
    Behavior on color {
        ColorAnimation { duration: NeoTheme.durationFast }
    }
}

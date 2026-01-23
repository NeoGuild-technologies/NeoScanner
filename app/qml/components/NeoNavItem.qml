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
        if (mouseArea.containsMouse) return NeoTheme.withAlpha(NeoTheme.surface0, 0.6)
        return "transparent"
    }
    
    border.width: selected ? 1 : 0
    border.color: selected ? NeoTheme.borderMedium : "transparent"
    
    // Selected glow bar on left
    Rectangle {
        id: glowBar
        visible: selected
        anchors.left: parent.left
        anchors.verticalCenter: parent.verticalCenter
        width: NeoTheme.sideNavGlowBarWidth
        height: parent.height * 0.5
        radius: 2
        
        gradient: Gradient {
            GradientStop { position: 0.0; color: NeoTheme.accentCyan }
            GradientStop { position: 1.0; color: NeoTheme.accentBlue }
        }
        
        // Note: Glow effect removed for Qt6 compatibility
    }
    
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: NeoTheme.spacing16
        anchors.rightMargin: NeoTheme.spacing16
        spacing: NeoTheme.spacing12
        
        // Icon (using FontAwesome)
        Text {
            width: NeoTheme.sideNavIconSize
            height: NeoTheme.sideNavIconSize
            
            font.family: "FontAwesome"
            font.pixelSize: NeoTheme.sideNavIconSize - 2
            text: {
                switch (iconName) {
                    case "folder": return "\uf07b" // fa-folder
                    case "camera": return "\uf030" // fa-camera
                    case "cube": return "\uf1b2"   // fa-cube
                    case "settings": return "\uf013" // fa-cog
                    default: return "\uf128" // fa-question
                }
            }
            color: selected ? NeoTheme.accentCyan : NeoTheme.textMuted
            
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            
            Behavior on color {
                ColorAnimation { duration: NeoTheme.durationFast }
            }
        }
        
        // Label
        Text {
            Layout.fillWidth: true
            text: root.text
            font.pixelSize: NeoTheme.fontSizeBody
            font.weight: selected ? NeoTheme.fontWeightMedium : NeoTheme.fontWeightRegular
            color: selected ? NeoTheme.textPrimary : NeoTheme.textSecondary
            
            Behavior on color {
                ColorAnimation { duration: NeoTheme.durationFast }
            }
            Behavior on font.weight {
                NumberAnimation { duration: NeoTheme.durationFast }
            }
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
    Behavior on border.width {
        NumberAnimation { duration: NeoTheme.durationFast }
    }
    Behavior on border.color {
        ColorAnimation { duration: NeoTheme.durationFast }
    }
}

import QtQuick 2.15
import QtQuick.Controls 2.15

import "../themes"

/**
 * Primary action button with a gradient background and icon.
 */
Button {
    id: root
    
    property string iconName: ""
    
    implicitWidth: 160
    implicitHeight: 40
    
    background: Rectangle {
        radius: NeoTheme.radiusMedium
        
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: NeoTheme.accentCyan }
            GradientStop { position: 0.5; color: NeoTheme.accentBlue }
            GradientStop { position: 1.0; color: NeoTheme.accentViolet }
        }
        
        // Hover/down effects
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: "white"
            opacity: root.hovered ? 0.15 : (root.down ? 0.25 : 0)
            Behavior on opacity { OpacityAnimator { duration: NeoTheme.durationFast } }
        }
        
        // Note: Glow effect removed for Qt6 compatibility
    }
    
    contentItem: Item {
        Row {
            anchors.centerIn: parent
            spacing: NeoTheme.spacing8
            
            // Icon
            Text {
                visible: iconName.length > 0
                font.family: "FontAwesome"
                font.pixelSize: NeoTheme.fontSizeBody
                text: {
                    switch (iconName) {
                        case "plus": return "\u002b" // fa-plus
                        case "scan": return "\uf030" // fa-camera
                        default: return ""
                    }
                }
                color: NeoTheme.background0
            }
            
            // Label
            Text {
                text: root.text
                font.pixelSize: NeoTheme.fontSizeBody
                font.weight: NeoTheme.fontWeightMedium
                color: NeoTheme.background0
            }
        }
    }
    
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
    }
}

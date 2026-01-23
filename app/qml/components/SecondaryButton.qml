import QtQuick 2.15
import QtQuick.Controls 2.15

import "../themes"

/**
 * Secondary action button with a subtle background.
 */
Button {
    id: root
    
    implicitWidth: 100
    implicitHeight: 36
    
    background: Rectangle {
        radius: NeoTheme.radiusMedium
        color: NeoTheme.surface0
        border.width: 1
        border.color: NeoTheme.borderSubtle
        
        // Hover/down effects
        Rectangle {
            anchors.fill: parent
            radius: parent.radius
            color: "white"
            opacity: root.hovered ? 0.1 : (root.down ? 0.15 : 0)
            Behavior on opacity { OpacityAnimator { duration: NeoTheme.durationFast } }
        }
    }
    
    contentItem: Text {
        text: root.text
        font.pixelSize: NeoTheme.fontSizeBody
        color: NeoTheme.textSecondary
        horizontalAlignment: Text.AlignHCenter
        verticalAlignment: Text.AlignVCenter
    }
    
    MouseArea {
        anchors.fill: parent
        cursorShape: Qt.PointingHandCursor
    }
}

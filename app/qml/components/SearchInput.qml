import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

import "../themes"

/**
 * A styled text input for search queries.
 */
TextField {
    id: root
    
    Layout.preferredWidth: 240
    implicitHeight: 40
    
    placeholderText: "Search..."
    
    background: Rectangle {
        radius: NeoTheme.radiusMedium
        color: NeoTheme.surface0
        border.width: 1
        border.color: root.activeFocus ? NeoTheme.accentCyan : NeoTheme.borderSubtle
        
        Behavior on border.color {
            ColorAnimation { duration: NeoTheme.durationFast }
        }
    }
    
    color: NeoTheme.textPrimary
    font.pixelSize: NeoTheme.fontSizeBody
    
    leftPadding: NeoTheme.spacing12
    rightPadding: NeoTheme.spacing12
    
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: NeoTheme.spacing12
        anchors.rightMargin: NeoTheme.spacing12
        spacing: NeoTheme.spacing8
        
        // Search Icon
        Text {
            font.family: "FontAwesome"
            font.pixelSize: NeoTheme.fontSizeBody
            text: "\uf002" // fa-search
            color: NeoTheme.textMuted
            verticalAlignment: Text.AlignVCenter
        }
    }
}

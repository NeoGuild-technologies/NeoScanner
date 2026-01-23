import QtQuick 2.15
import QtQuick.Layouts 1.15

import "../themes"

/**
 * A card for displaying a single statistic.
 */
Rectangle {
    id: root
    
    property string label: ""
    property string value: ""
    property color valueColor: NeoTheme.textPrimary
    
    Layout.fillWidth: true
    height: 56
    radius: NeoTheme.radiusSmall
    color: NeoTheme.surface0
    
    Column {
        anchors.centerIn: parent
        spacing: 4
        
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.value
            font.pixelSize: NeoTheme.fontSizeSection
            font.weight: NeoTheme.fontWeightMedium
            color: root.valueColor
        }
        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.label
            font.pixelSize: NeoTheme.fontSizeMicro
            color: NeoTheme.textMuted
        }
    }
}

import QtQuick 2.15
import QtQuick.Layouts 1.15

import "../themes"

/**
 * Navigation Header for the main sidebar.
 * Displays the app logo and name.
 */
Item {
    id: root
    
    Layout.fillWidth: true
    Layout.preferredHeight: 80
    
    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: NeoTheme.spacing16
        anchors.rightMargin: NeoTheme.spacing16
        spacing: NeoTheme.spacing12
        
        // App Icon
        Item {
            id: iconWrapper
            width: 48
            height: 48
            
            // Icon background glow (simplified - no glow effect)
            Rectangle {
                anchors.fill: parent
                radius: parent.width / 2
                color: NeoTheme.accentBlue
                opacity: 0.25
            }
            
            // Icon image
            Image {
                id: appIcon
                anchors.centerIn: parent
                width: parent.width * 0.9
                height: parent.height * 0.9
                source: "../../resources/icons/app_icon.png"
                smooth: true
                mipmap: true
                
                // Note: DropShadow effect removed for Qt6 compatibility
            }
        }
        
        // App Title
        ColumnLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignVCenter
            spacing: 2
            
            Text {
                text: "NeoScanner"
                font.pixelSize: NeoTheme.fontSizeSectionLarge
                font.weight: NeoTheme.fontWeightSemiBold
                color: NeoTheme.textPrimary
                font.letterSpacing: NeoTheme.letterSpacingWide
            }
            Text {
                text: "by NeoGuild"
                font.pixelSize: NeoTheme.fontSizeMicro
                color: NeoTheme.textMuted
            }
        }
    }
}

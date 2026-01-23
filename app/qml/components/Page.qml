import QtQuick 2.15
import QtQuick.Layouts 1.15

import "../themes"

/**
 * A basic page component with consistent padding.
 */
Item {
    id: root
    
    ColumnLayout {
        anchors.fill: parent
        anchors.margins: NeoTheme.spacing24
        spacing: NeoTheme.spacing24
        
        default property alias content: pageContent.data
        
        ColumnLayout {
            id: pageContent
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: NeoTheme.spacing16
        }
    }
}

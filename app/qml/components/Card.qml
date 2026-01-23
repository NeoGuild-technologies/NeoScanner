import QtQuick 2.15

import "../themes"

/**
 * A styled card component with a glassmorphism effect.
 */
Rectangle {
    id: root
    
    radius: NeoTheme.radiusLarge
    color: NeoTheme.withAlpha(NeoTheme.surface0, 0.75)
    border.width: 1
    border.color: NeoTheme.borderSubtle
    
    default property alias content: contentItem.data
    
    // Note: Drop shadow effect removed for Qt6 compatibility
    // To re-enable, use Qt5Compat.GraphicalEffects
    
    Item {
        id: contentItem
        anchors.fill: parent
        anchors.margins: NeoTheme.paddingCard
    }
}

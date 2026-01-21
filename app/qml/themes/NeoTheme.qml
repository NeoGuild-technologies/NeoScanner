pragma Singleton
import QtQuick 2.15

/**
 * NeoScanner Design System
 * NeoGuild Technologies
 * 
 * Premium dark-mode dashboard theme with soft-glow gradients,
 * glass panels, and cyan->blue->violet accents.
 */
QtObject {
    id: theme
    
    // =========================================================================
    // COLOR PALETTE
    // =========================================================================
    
    // Base / Surfaces
    readonly property color background0: "#070B14"      // Near-black navy (app background)
    readonly property color background1: "#0B1224"      // Deep navy (secondary background)
    readonly property color surface0: "#101A33"         // Cards
    readonly property color surface1: "#131F3D"         // Elevated surfaces
    readonly property color border: "#233055"           // Border/subtle (use with opacity)
    readonly property color divider: "#1B2746"          // Dividers
    
    // Border with opacity variants
    readonly property color borderSubtle: Qt.rgba(0.137, 0.188, 0.333, 0.35)  // 35% opacity
    readonly property color borderMedium: Qt.rgba(0.137, 0.188, 0.333, 0.45)  // 45% opacity
    readonly property color borderStrong: Qt.rgba(0.137, 0.188, 0.333, 0.55)  // 55% opacity
    
    // Text Colors
    readonly property color textPrimary: "#EAF0FF"      // Primary text
    readonly property color textSecondary: "#B8C4E6"    // Secondary text
    readonly property color textMuted: "#7F8BB0"        // Muted text
    readonly property color textDisabled: "#566183"     // Disabled text
    
    // Accent Gradient Colors (NeoGuild)
    readonly property color accentCyan: "#21D4FD"       // Cyan
    readonly property color accentSky: "#2F9BFF"        // Sky blue
    readonly property color accentBlue: "#2B6CFF"       // Blue
    readonly property color accentViolet: "#7A5CFF"     // Violet
    
    // Status Colors
    readonly property color statusSuccess: "#3EF0A8"    // Success green
    readonly property color statusWarning: "#FFC14A"    // Warning amber
    readonly property color statusError: "#FF4D6D"      // Error red
    readonly property color statusInfo: "#4AA3FF"       // Info blue
    
    // =========================================================================
    // GRADIENTS
    // =========================================================================
    
    // Primary accent gradient stops (for use in Gradient items)
    readonly property var accentGradientStops: [
        { position: 0.0, color: "#21D4FD" },
        { position: 0.5, color: "#2B6CFF" },
        { position: 1.0, color: "#7A5CFF" }
    ]
    
    // Surface gradient for cards (subtle depth)
    readonly property var surfaceGradientStops: [
        { position: 0.0, color: "#131F3D" },
        { position: 1.0, color: "#101A33" }
    ]
    
    // =========================================================================
    // GLOW EFFECTS
    // =========================================================================
    
    readonly property int glowBlurSmall: 12
    readonly property int glowBlurMedium: 20
    readonly property int glowBlurLarge: 28
    
    readonly property real glowOpacityLow: 0.20
    readonly property real glowOpacityMedium: 0.32
    readonly property real glowOpacityHigh: 0.45
    
    // =========================================================================
    // TYPOGRAPHY
    // =========================================================================
    
    // Font family (geometric sans)
    readonly property string fontFamily: "Inter, Manrope, -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif"
    
    // Font sizes
    readonly property int fontSizeTitle: 28           // 24-32
    readonly property int fontSizeTitleLarge: 32
    readonly property int fontSizeTitleSmall: 24
    readonly property int fontSizeSection: 17         // 16-18
    readonly property int fontSizeSectionLarge: 18
    readonly property int fontSizeBody: 14            // 13-14
    readonly property int fontSizeBodySmall: 13
    readonly property int fontSizeMicro: 11           // 11-12
    readonly property int fontSizeMicroLarge: 12
    
    // Font weights
    readonly property int fontWeightLight: 300
    readonly property int fontWeightRegular: 400
    readonly property int fontWeightMedium: 500
    readonly property int fontWeightSemiBold: 600
    readonly property int fontWeightBold: 700
    
    // Letter spacing
    readonly property real letterSpacingNormal: 0
    readonly property real letterSpacingWide: 0.5     // For labels
    readonly property real letterSpacingWider: 1.0    // For side-nav categories
    
    // Line heights
    readonly property real lineHeightTight: 1.2
    readonly property real lineHeightNormal: 1.5
    readonly property real lineHeightRelaxed: 1.75
    
    // =========================================================================
    // SPACING
    // =========================================================================
    
    readonly property int spacing2: 2
    readonly property int spacing4: 4
    readonly property int spacing6: 6
    readonly property int spacing8: 8
    readonly property int spacing10: 10
    readonly property int spacing12: 12
    readonly property int spacing16: 16
    readonly property int spacing20: 20
    readonly property int spacing24: 24
    readonly property int spacing32: 32
    readonly property int spacing40: 40
    readonly property int spacing48: 48
    readonly property int spacing64: 64
    
    // Padding presets
    readonly property int paddingCard: 20            // 16-24 range
    readonly property int paddingCardCompact: 16
    readonly property int paddingCardSpacious: 24
    readonly property int paddingContent: 16
    readonly property int paddingSection: 24
    
    // =========================================================================
    // BORDER RADIUS
    // =========================================================================
    
    readonly property int radiusSmall: 6
    readonly property int radiusMedium: 10           // Buttons/inputs (10-12)
    readonly property int radiusLarge: 14            // Cards (14-18)
    readonly property int radiusXLarge: 18
    readonly property int radiusRound: 9999          // Pill shape
    
    // =========================================================================
    // SHADOWS
    // =========================================================================
    
    // Soft, layered shadows (avoiding hard black drops)
    readonly property string shadowSmall: "0 2px 8px rgba(0, 0, 0, 0.15)"
    readonly property string shadowMedium: "0 4px 16px rgba(0, 0, 0, 0.2)"
    readonly property string shadowLarge: "0 8px 32px rgba(0, 0, 0, 0.25)"
    readonly property string shadowElevated: "0 12px 48px rgba(0, 0, 0, 0.3)"
    
    // Shadow properties for Qt (use in layer.effect)
    readonly property int shadowOffsetY: 4
    readonly property int shadowBlur: 16
    readonly property color shadowColor: Qt.rgba(0, 0, 0, 0.2)
    
    // =========================================================================
    // ANIMATION / MOTION
    // =========================================================================
    
    // Durations (in milliseconds)
    readonly property int durationFast: 150
    readonly property int durationNormal: 200
    readonly property int durationSlow: 260
    readonly property int durationPanel: 220         // Panel transitions (180-260)
    
    // Easing curves
    readonly property int easingType: Easing.OutQuad  // ease-out
    readonly property int easingTypeIn: Easing.InQuad
    readonly property int easingTypeInOut: Easing.InOutQuad
    
    // =========================================================================
    // COMPONENT SIZES
    // =========================================================================
    
    // Buttons
    readonly property int buttonHeightSmall: 32
    readonly property int buttonHeightMedium: 40
    readonly property int buttonHeightLarge: 48
    readonly property int buttonPaddingH: 16
    readonly property int buttonPaddingHLarge: 24
    
    // Inputs
    readonly property int inputHeight: 40
    readonly property int inputHeightLarge: 48
    readonly property int inputPaddingH: 12
    
    // Side navigation
    readonly property int sideNavWidth: 260
    readonly property int sideNavItemHeight: 44
    readonly property int sideNavIconSize: 20
    readonly property int sideNavGlowBarWidth: 3
    
    // Cards
    readonly property int cardMinHeight: 120
    
    // Icons
    readonly property int iconSizeSmall: 16
    readonly property int iconSizeMedium: 20
    readonly property int iconSizeLarge: 24
    readonly property int iconSizeXLarge: 32
    
    // =========================================================================
    // Z-INDEX LAYERS
    // =========================================================================
    
    readonly property int zIndexBase: 0
    readonly property int zIndexDropdown: 100
    readonly property int zIndexSticky: 200
    readonly property int zIndexModal: 300
    readonly property int zIndexPopover: 400
    readonly property int zIndexTooltip: 500
    readonly property int zIndexToast: 600
    
    // =========================================================================
    // HELPER FUNCTIONS
    // =========================================================================
    
    /**
     * Get accent gradient as a Gradient object
     */
    function createAccentGradient(angle) {
        // Note: angle in degrees, 135 = top-left to bottom-right
        return Qt.createQmlObject(
            'import QtQuick 2.15; Gradient { ' +
            'GradientStop { position: 0.0; color: "' + accentCyan + '" } ' +
            'GradientStop { position: 0.5; color: "' + accentBlue + '" } ' +
            'GradientStop { position: 1.0; color: "' + accentViolet + '" } }',
            theme
        )
    }
    
    /**
     * Lighten a color
     */
    function lighten(color, amount) {
        return Qt.lighter(color, 1 + amount)
    }
    
    /**
     * Darken a color
     */
    function darken(color, amount) {
        return Qt.darker(color, 1 + amount)
    }
    
    /**
     * Set alpha on a color
     */
    function withAlpha(color, alpha) {
        return Qt.rgba(color.r, color.g, color.b, alpha)
    }
}

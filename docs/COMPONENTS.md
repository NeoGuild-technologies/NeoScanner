# NeoScanner UI Component Library

## Overview

All components follow the NeoScanner design system defined in `NeoTheme.qml`.
Components are built with QML and designed for the premium dark-mode aesthetic.

---

## Core Components

### NeoButton

Primary action button with gradient, glow effects on hover.

**Variants:**
- `primary` - Accent gradient background
- `secondary` - Surface background with border
- `destructive` - Error color background
- `ghost` - Transparent with hover highlight

**States:**
- Default
- Hover (brightness + subtle lift + glow)
- Pressed (scale down slightly)
- Disabled (opacity 50%, no interactions)
- Loading (spinner replaces text)

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `text` | string | "" | Button label |
| `variant` | enum | "primary" | Button style variant |
| `size` | enum | "medium" | "small", "medium", "large" |
| `icon` | url | null | Optional left icon |
| `iconRight` | url | null | Optional right icon |
| `loading` | bool | false | Show loading spinner |
| `disabled` | bool | false | Disable interactions |

**Signals:**
- `clicked()`

**Example:**
```qml
NeoButton {
    text: "Start Scan"
    variant: "primary"
    size: "large"
    icon: "qrc:/icons/play.svg"
    onClicked: scanController.start()
}
```

---

### NeoCard

Container card with glass effect and subtle gradient.

**Variants:**
- `default` - Standard surface card
- `elevated` - Slightly brighter, more shadow
- `outlined` - Border only, transparent background

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `title` | string | "" | Optional header title |
| `subtitle` | string | "" | Optional subtitle |
| `padding` | int | 20 | Internal padding |
| `radius` | int | 14 | Corner radius |
| `showHeader` | bool | false | Show title section |

**Slots:**
- `header` - Custom header content
- `default` - Main content area
- `footer` - Optional footer actions

**Example:**
```qml
NeoCard {
    title: "Live View"
    showHeader: true
    
    // Main content
    Image {
        anchors.fill: parent
        source: cameraController.previewImage
    }
    
    footer: Row {
        NeoButton { text: "RGB"; variant: "ghost" }
        NeoButton { text: "Depth"; variant: "ghost" }
    }
}
```

---

### NeoInput

Text input with dark glass style and cyan focus ring.

**Variants:**
- `default` - Standard text input
- `search` - With search icon prefix
- `password` - Obscured text with toggle

**States:**
- Default
- Focused (cyan glow border)
- Error (red border + message)
- Disabled

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `placeholder` | string | "" | Placeholder text |
| `value` | string | "" | Current value |
| `variant` | enum | "default" | Input type |
| `error` | string | "" | Error message |
| `icon` | url | null | Left icon |
| `disabled` | bool | false | Disable input |

**Signals:**
- `valueChanged(string)`
- `submitted()`

**Example:**
```qml
NeoInput {
    placeholder: "Search projects..."
    variant: "search"
    onValueChanged: projectList.filter(value)
}
```

---

### NeoToggle

Pill-shaped toggle switch with cyan glow when active.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `checked` | bool | false | Toggle state |
| `label` | string | "" | Optional label |
| `labelPosition` | enum | "right" | "left" or "right" |
| `disabled` | bool | false | Disable toggle |

**Signals:**
- `toggled(bool)`

**Example:**
```qml
NeoToggle {
    label: "Enable IR Emitter"
    checked: cameraSettings.irEmitter
    onToggled: cameraSettings.irEmitter = checked
}
```

---

### NeoSelect / NeoDropdown

Dropdown selector with dark glass style.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `model` | array | [] | Options list |
| `currentIndex` | int | -1 | Selected index |
| `currentValue` | var | null | Selected value |
| `placeholder` | string | "Select..." | Empty state text |
| `disabled` | bool | false | Disable selector |

**Signals:**
- `selected(int index, var value)`

**Example:**
```qml
NeoSelect {
    model: cameraController.devices
    placeholder: "Select Camera"
    onSelected: cameraController.connect(value.deviceId)
}
```

---

### NeoSlider

Range slider for settings values.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `value` | real | 0 | Current value |
| `from` | real | 0 | Minimum value |
| `to` | real | 100 | Maximum value |
| `stepSize` | real | 1 | Step increment |
| `label` | string | "" | Label text |
| `showValue` | bool | true | Display current value |
| `unit` | string | "" | Value unit suffix |

**Signals:**
- `valueChanged(real)`

**Example:**
```qml
NeoSlider {
    label: "Voxel Size"
    value: reconstructionSettings.voxelSize
    from: 0.001
    to: 0.02
    stepSize: 0.001
    unit: "m"
    onValueChanged: reconstructionSettings.voxelSize = value
}
```

---

### NeoProgress

Progress bar with gradient fill.

**Variants:**
- `linear` - Horizontal bar
- `circular` - Circular progress ring

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `value` | real | 0 | Progress (0-1) |
| `indeterminate` | bool | false | Animated indefinite state |
| `variant` | enum | "linear" | Visual style |
| `showLabel` | bool | false | Show percentage |
| `color` | color | accent | Fill color |

**Example:**
```qml
NeoProgress {
    value: exportController.progress
    showLabel: true
}
```

---

### NeoStatusPill

Small status indicator pill.

**Variants (by status):**
- `success` - Green
- `warning` - Amber
- `error` - Red
- `info` - Blue
- `neutral` - Gray

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `text` | string | "" | Status text |
| `status` | enum | "neutral" | Color variant |
| `icon` | url | null | Optional icon |

**Example:**
```qml
NeoStatusPill {
    text: "Connected"
    status: "success"
    icon: "qrc:/icons/check.svg"
}
```

---

### NeoTooltip

Hover tooltip with arrow.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `text` | string | "" | Tooltip content |
| `position` | enum | "top" | "top", "bottom", "left", "right" |
| `delay` | int | 500 | Show delay (ms) |

**Example:**
```qml
NeoButton {
    text: "Export"
    NeoTooltip {
        text: "Export scan to file"
        position: "bottom"
    }
}
```

---

### NeoModal / NeoDialog

Modal dialog overlay.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `title` | string | "" | Dialog title |
| `visible` | bool | false | Show/hide dialog |
| `closable` | bool | true | Show close button |
| `width` | int | 480 | Dialog width |

**Slots:**
- `default` - Dialog content
- `footer` - Action buttons

**Signals:**
- `closed()`

**Example:**
```qml
NeoDialog {
    id: exportDialog
    title: "Export Scan"
    
    Column {
        NeoSelect { model: ["PLY", "OBJ", "GLB"] }
        NeoToggle { label: "Include texture" }
    }
    
    footer: Row {
        NeoButton { text: "Cancel"; variant: "secondary"; onClicked: exportDialog.visible = false }
        NeoButton { text: "Export"; onClicked: doExport() }
    }
}
```

---

## Navigation Components

### NeoSideNav

Left sidebar navigation panel.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `model` | array | [] | Navigation items |
| `currentIndex` | int | 0 | Active item |
| `collapsed` | bool | false | Collapsed state |

**Item Model:**
```qml
{
    label: "Projects",
    icon: "qrc:/icons/folder.svg",
    badge: 3  // Optional notification badge
}
```

**Signals:**
- `itemSelected(int index)`

**Features:**
- Selected item shows accent glow bar on left edge
- Hover state brightens surface
- Icon + text layout
- Collapsible to icons-only mode

---

### NeoHeader

Top header bar with title, search, and actions.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `title` | string | "" | Page title |
| `showSearch` | bool | false | Show search input |
| `showBackButton` | bool | false | Show back navigation |

**Slots:**
- `left` - Left side content (back button area)
- `center` - Center content (title/search)
- `right` - Right side actions

**Example:**
```qml
NeoHeader {
    title: "Scan Workspace"
    showSearch: true
    
    right: Row {
        NeoButton { icon: "qrc:/icons/settings.svg"; variant: "ghost" }
        NeoButton { text: "Start Scan"; variant: "primary" }
    }
}
```

---

### NeoTabs

Tab navigation for sub-views.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `model` | array | [] | Tab items |
| `currentIndex` | int | 0 | Active tab |

**Signals:**
- `tabSelected(int index)`

---

## Data Display Components

### NeoTable

Data table with sorting and selection.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `model` | array | [] | Row data |
| `columns` | array | [] | Column definitions |
| `sortColumn` | string | "" | Current sort column |
| `sortOrder` | enum | "asc" | Sort direction |
| `selectable` | bool | false | Enable row selection |

**Column Definition:**
```qml
{
    key: "name",
    label: "Name",
    width: 200,
    sortable: true,
    render: function(value, row) { return value }  // Optional custom render
}
```

**Signals:**
- `rowClicked(int index, var row)`
- `sortChanged(string column, string order)`

---

### NeoList

Scrollable list with items.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `model` | array | [] | List items |
| `delegate` | Component | null | Item renderer |
| `emptyText` | string | "No items" | Empty state message |

---

### NeoMetric

Single metric display card.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `label` | string | "" | Metric label |
| `value` | string | "" | Metric value |
| `unit` | string | "" | Value unit |
| `icon` | url | null | Optional icon |
| `trend` | enum | null | "up", "down", null |

**Example:**
```qml
NeoMetric {
    label: "Frames Captured"
    value: "1,234"
    icon: "qrc:/icons/layers.svg"
}
```

---

## Scan-Specific Components

### NeoQualityMeter

Radial quality indicator for tracking confidence.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `value` | real | 0 | Quality (0-1) |
| `label` | string | "Quality" | Center label |
| `thresholds` | object | {...} | Color thresholds |

**Thresholds:**
```qml
{
    good: 0.7,    // Green above this
    warning: 0.4  // Yellow above this, red below
}
```

---

### NeoCoverageMap

2D coverage visualization showing scanned areas.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `coverageData` | array | [] | Coverage grid |
| `resolution` | int | 64 | Grid resolution |

---

### NeoDepthPreview

Depth image display with colormap.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `source` | image | null | Depth image |
| `colormap` | enum | "turbo" | "turbo", "viridis", "magma" |
| `minDepth` | real | 0.1 | Min depth (m) |
| `maxDepth` | real | 10 | Max depth (m) |

---

### NeoPointCloudView

3D point cloud visualization.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `pointCloud` | object | null | Point cloud data |
| `pointSize` | real | 2 | Point render size |
| `showGrid` | bool | true | Show ground grid |
| `showAxes` | bool | true | Show XYZ axes |

**Controls:**
- Left drag: Orbit
- Right drag: Pan
- Scroll: Zoom

---

### NeoMeshView

3D mesh visualization with material controls.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `mesh` | object | null | Mesh data |
| `wireframe` | bool | false | Show wireframe |
| `showVertexColors` | bool | true | Use vertex colors |
| `lighting` | enum | "default" | Lighting preset |

---

## Layout Components

### NeoSplitter

Resizable panel splitter.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `orientation` | enum | "horizontal" | Split direction |
| `initialRatio` | real | 0.5 | Initial split ratio |
| `minSize` | int | 200 | Min panel size |

---

### NeoScrollArea

Styled scrollable container.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `showScrollbar` | bool | true | Show scrollbar |
| `scrollbarPolicy` | enum | "auto" | "auto", "always", "never" |

---

## Feedback Components

### NeoToast

Notification toast message.

**Usage via singleton:**
```qml
NeoToast.show({
    message: "Scan exported successfully",
    type: "success",  // "success", "error", "warning", "info"
    duration: 3000
})
```

---

### NeoSpinner

Loading spinner.

**Props:**
| Property | Type | Default | Description |
|----------|------|---------|-------------|
| `size` | int | 32 | Spinner size |
| `color` | color | accent | Spinner color |

---

## Icon Set

Use thin-line icons with rounded corners.

### Scan Actions
- `camera` - Camera/capture
- `play` - Start scan
- `pause` - Pause scan
- `stop` - Stop scan
- `pointcloud` - Point cloud
- `mesh` - Mesh object
- `target` - Reticle/target
- `cube` - 3D object

### File Operations
- `folder` - Project folder
- `file` - Generic file
- `export` - Export box
- `import` - Import arrow
- `save` - Save disk
- `download` - Download arrow

### UI Controls
- `settings` - Gear/cog
- `sliders` - Adjustment sliders
- `search` - Magnifying glass
- `close` - X close
- `chevron-down` - Dropdown arrow
- `chevron-right` - Navigation arrow
- `check` - Checkmark
- `plus` - Add
- `minus` - Remove
- `trash` - Delete

### Status
- `info` - Info circle
- `warning` - Warning triangle
- `error` - Error circle
- `success` - Check circle

---

## Component File Structure

```
app/qml/components/
├── buttons/
│   └── NeoButton.qml
├── inputs/
│   ├── NeoInput.qml
│   ├── NeoSelect.qml
│   ├── NeoSlider.qml
│   └── NeoToggle.qml
├── display/
│   ├── NeoCard.qml
│   ├── NeoMetric.qml
│   ├── NeoProgress.qml
│   ├── NeoStatusPill.qml
│   └── NeoTable.qml
├── navigation/
│   ├── NeoSideNav.qml
│   ├── NeoHeader.qml
│   └── NeoTabs.qml
├── feedback/
│   ├── NeoModal.qml
│   ├── NeoToast.qml
│   ├── NeoTooltip.qml
│   └── NeoSpinner.qml
├── scan/
│   ├── NeoQualityMeter.qml
│   ├── NeoCoverageMap.qml
│   ├── NeoDepthPreview.qml
│   ├── NeoPointCloudView.qml
│   └── NeoMeshView.qml
└── layout/
    ├── NeoSplitter.qml
    └── NeoScrollArea.qml
```

# Artifact System - Extensible Rendering Architecture

## Overview

The Spotify Stats Analyzer now uses a **plugin-based artifact rendering system** that allows new visual artifacts to be added without modifying core application logic. This document describes the architecture and how to extend it.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                   app.js (Core)                     │
│  - Data fetching                                    │
│  - State management                                 │
│  - Registry initialization                          │
│  - Artifact dispatch loop                           │
└─────────────────────────────────────────────────────┘
                         │
         ┌───────────────┼───────────────┐
         ▼               ▼               ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────┐
│ Plugin: 1    │  │ Plugin: 2    │  │ Plugin: N    │
│ intent.js    │  │ journal.js   │  │ future.js    │
│              │  │              │  │              │
│ - canRender  │  │ - canRender  │  │ - canRender  │
│ - render()   │  │ - render()   │  │ - render()   │
└──────────────┘  └──────────────┘  └──────────────┘
```

## Core Components

### 1. ArtifactRegistry (artifact-system.js)

Singleton registry that manages all artifact types:

- `getInstance()` - Get the singleton instance
- `init()` - Initialize the system (injects CSS, sets up listeners)
- `register(type, rendererClass, config)` - Register a new artifact type
- `getRenderer(type, elementId)` - Get or create a renderer instance
- `renderArtifact(type, data, elementId)` - Dispatch rendering to appropriate renderer

### 2. ArtifactRenderer (Base Class)

All artifacts must extend this class:

```javascript
class MyCustomArtifact extends window.ArtifactRenderer {
    constructor(elementId, config = {}) {
        super(elementId, config);
    }

    // Optional: Define when this artifact should render
    canRender(data) {
        return !!(data && data.someField && this.getElement());
    }

    // Required: Implement rendering logic
    async _doRender(data, element) {
        element.innerHTML = `...`;
    }
}
```

## Creating a New Artifact Plugin

### Step 1: Create the artifact class file

Create a new file like `static/js/my-artifact.js`:

```javascript
/**
 * My Custom Artifact Plugin
 */

(function() {
    'use strict';

    class MyCustomArtifact extends window.ArtifactRenderer {
        constructor(elementId, config = {}) {
            super(elementId || 'default-element-id', config);
        }

        /**
         * Override to define rendering conditions
         */
        canRender(data) {
            // Return true if this artifact should render the given data
            return !!(data && data.value && this.getElement());
        }

        /**
         * Required: Core rendering logic
         * @param {*} data - The data to render
         * @param {HTMLElement} element - Target DOM element
         * @protected
         */
        async _doRender(data, element) {
            element.innerHTML = `
                <div class="artifact-card artifact-delay-100">
                    <span class="artifact-icon">🎯</span>
                    <div class="artifact-content">${data.value}</div>
                </div>
            `;
        }

        /**
         * Helper: Escape HTML
         */
        _escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    }

    // Export for registration
    window.MyCustomArtifact = MyCustomArtifact;

})();
```

### Step 2: Add CSS styles (optional)

Add styles to `static/css/artifacts.css`:

```css
.my-custom-artifact {
    /* Your styles here */
}
```

### Step 3: Register the artifact

In `static/js/app.js`, add registration after initialization:

```javascript
const ArtifactRegistrySystem = window.ArtifactRegistry.getInstance();

if (window.MyCustomArtifact) {
    ArtifactRegistrySystem.register('my-custom-artifact', window.MyCustomArtifact, {
        elementId: 'custom-element-id'  // Optional: default element ID
    });
}
```

### Step 4: Add target element in HTML

In `static/index.html`, add a container element:

```html
<div id="custom-element-id" data-artifact-target data-artifact-type="my-custom-artifact"></div>
```

### Step 5: Load the script

Add the script tag to `index.html` **before** app.js:

```html
<script src="/static/js/my-artifact.js"></script>
<script src="/static/js/artifact-system.js"></script>
<!-- other plugins... -->
<script src="/static/js/app.js?v=6"></script>
```

## Existing Artifacts

| Type | File | Description | Element ID |
|------|------|----------|-----|-
| `session-intent` | intent-artifact.js | Displays classification and intent text | `llm-intent` |
| `neural-journal` | journal-artifact.js | Journal summary in elegant format | `llm-journal` |
| `classification-ring` | intent-artifact.js | Compact ring visualization | `llm-classification-tag` |
| `summary-insights-card` | insights-card.js | Demo artifact with stats display | `insights-card-demo` |

## Rendering from app.js

Use the unified dispatcher function:

```javascript
// Inside any async function in app.js:
async function renderArtifact(type, data, elementId) {
    if (window.ArtifactRegistrySystem) {
        return await window.ArtifactRegistrySystem.renderArtifact(
            type,
            data,
            elementId
        );
    } else {
        console.warn(`No renderer found for artifact type: ${type}`);
        return false;
    }
}

// Usage in fetch functions:
async function someDataFetcher() {
    const result = await fetchData();
    if (result) {
        await renderArtifact('session-intent', result, 'llm-intent');
    }
}
```

## Benefits

1. **No core logic changes needed** - Adding new artifacts doesn't require modifying app.js
2. **Self-contained plugins** - Each artifact file is independent and testable
3. **canRender() hooks** - Artifacts automatically skip rendering when data is insufficient
4. **Error boundaries** - Individual render failures don't break the UI
5. **Type discovery** - HTML elements can declare their artifact type with `data-artifact-type`

## Testing

Run the test script in browser console:

```javascript
// Copy from test-artifacts.js or run:
(function() {
    const registry = window.ArtifactRegistrySystem;
    console.log('Registered:', registry.getRegisteredTypes());
})();
```

Or open `test-artifacts.js` and paste into console.

## Migration Notes

- The old `ArtifactRenderer.renderSessionIntent()` and `renderJournal()` methods are now deprecated but still supported via backwards compatibility shim in `neural-artifacts.js`
- The `typeWriter` function has been removed from app.js - use the artifact system for typing effects
- CSS injection from JavaScript has been replaced with proper stylesheet loading

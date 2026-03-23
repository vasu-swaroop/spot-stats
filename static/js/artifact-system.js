/**
 * Artifact System - Plugin architecture for extensible rendering
 * Provides a registry and standard interface for LLM artifacts
 */

(function() {
    'use strict';

    /**
     * Base class for all artifact renderers
     * Implementers should extend this class and register with ArtifactRegistry
     */
    class ArtifactRenderer {
        constructor(elementId, config = {}) {
            this.elementId = elementId;
            this.config = config;
            this.element = null;
            this.disposed = false;
        }

        /**
         * Get the target DOM element
         * @returns {HTMLElement|null}
         */
        getElement() {
            if (this.disposed) return null;
            if (!this.elementId) return null;
            if (!this.element) {
                this.element = document.getElementById(this.elementId);
            }
            return this.element;
        }

        /**
         * Check if this renderer should handle the given data
         * Override in subclasses to define rendering conditions
         * @param {*} data - The data to render
         * @returns {boolean}
         */
        canRender(data) {
            return !!(data && this.getElement());
        }

        /**
         * Render the artifact using the provided data
         * Override in subclasses - implement rendering logic
         * Must be async and return a promise
         * @param {*} data
         * @returns {Promise<{success: boolean, error?: string}>}
         */
        async render(data) {
            const element = this.getElement();
            if (!element || !data) {
                return { success: false, error: 'No element or data available' };
            }

            try {
                await this._doRender(data, element);
                return { success: true };
            } catch (error) {
                console.error(`Artifact render failed for ${this.constructor.name}:`, error);
                element.innerHTML = `
                    <div class="artifact-error">
                        <span class="artifact-icon">⚠️</span>
                        <p>${error.message || 'Rendering error'}</p>
                    </div>
                `;
                return { success: false, error: error.message };
            }
        }

        /**
         * Core render implementation - must be overridden by subclasses
         * @param {*} data
         * @param {HTMLElement} element
         * @protected
         */
        async _doRender(data, element) {
            throw new Error('_doRender must be implemented by subclass');
        }

        /**
         * Cleanup and dispose of the renderer
         */
        dispose() {
            this.disposed = true;
            this.element = null;
        }
    }

    /**
     * Central registry for managing artifact renderers
     * Singleton pattern - initialize once and reuse
     */
    class ArtifactRegistry {
        constructor() {
            this.renderers = new Map();
            this.configs = new Map();
            this.initialized = false;
        }

        /**
         * Get singleton instance
         * @returns {ArtifactRegistry}
         */
        static getInstance() {
            if (!window.ArtifactRegistryInstance) {
                window.ArtifactRegistryInstance = new ArtifactRegistry();
            }
            return window.ArtifactRegistryInstance;
        }

        /**
         * Initialize the registry - must be called before using other methods
         */
        init() {
            if (this.initialized) return;

            console.log('🧠 Artifact System: Initializing registry...');

            // Inject artifact CSS animations
            this._injectCSS();

            this.initialized = true;
            console.log('✅ Artifact System: Registry initialized');
        }

        /**
         * Register a new artifact renderer type
         * @param {string} type - Unique identifier for the artifact type
         * @param {Function} rendererClass - The class extending ArtifactRenderer
         * @param {Object} config - Optional configuration (e.g., default elementId, canRender predicate)
         */
        register(type, rendererClass, config = {}) {
            if (!rendererClass.prototype || !(rendererClass.prototype instanceof ArtifactRenderer)) {
                console.error(`Invalid renderer class for type "${type}"`);
                return false;
            }

            this.configs.set(type, config);
            this.renderers.set(type, new rendererClass(config.elementId || '', config));

            // Auto-create element if specified in config
            if (config.autoCreateElement) {
                this._ensureElementExists(config.autoCreateElement);
            }

            console.log(`📦 Artifact System: Registered artifact type "${type}"`);
            return true;
        }

        /**
         * Get a renderer instance for the given type and elementId
         * Creates a new instance if needed
         * @param {string} type
         * @param {string} [elementId] - Optional override for default elementId
         * @returns {ArtifactRenderer|null}
         */
        getRenderer(type, elementId) {
            const config = this.configs.get(type);
            if (!config) return null;

            let renderer = this.renderers.get(type);

            // Create new instance with custom elementId if provided
            if (elementId && (!renderer || renderer.elementId !== elementId)) {
                renderer = new window.ArtifactRegistryInstance.constructor(config.prototypeClass)(
                    elementId,
                    config
                );
                this.renderers.set(type, renderer);
            }

            return renderer;
        }

        /**
         * Render an artifact by type, dispatching to the appropriate renderer
         * @param {string} type - The artifact type identifier
         * @param {*} data - The data to render
         * @param {string} [elementId] - Optional target element ID
         * @returns {Promise<boolean>}
         */
        async renderArtifact(type, data, elementId) {
            if (!this.initialized) {
                console.warn('Artifact System: Registry not initialized');
                return false;
            }

            const renderer = this.getRenderer(type, elementId);
            if (!renderer) {
                console.warn(`Artifact System: No renderer found for type "${type}"`);
                return false;
            }

            // Check if this renderer should handle the data
            if (config.canRender && !config.canRender(data)) {
                console.debug(`Artifact System: ${type} renderer skipped - canRender returned false`);
                return false;
            }

            const result = await renderer.render(data);
            return result.success;
        }

        /**
         * Check if a renderer exists for the given type
         * @param {string} type
         * @returns {boolean}
         */
        hasRenderer(type) {
            return this.configs.has(type);
        }

        /**
         * Get all registered artifact types
         * @returns {string[]}
         */
        getRegisteredTypes() {
            return Array.from(this.configs.keys());
        }

        /**
         * Inject necessary CSS for artifact animations and styles
         * @private
         */
        _injectCSS() {
            const existing = document.getElementById('artifact-system-styles');
            if (existing) return;

            const style = document.createElement('style');
            style.id = 'artifact-system-styles';
            style.textContent = `
                @keyframes fadeInCard {
                    from { opacity: 0; transform: translateY(20px); }
                    to { opacity: 1; transform: translateY(0); }
                }

                @keyframes artifact-shine {
                    0% { left: -100%; }
                    100% { left: 100%; }
                }

                .artifact-card {
                    background: rgba(255, 255, 255, 0.03);
                    border-radius: 24px;
                    padding: 30px;
                    border: 1px solid rgba(255, 255, 255, 0.08);
                    position: relative;
                    overflow: hidden;
                    transition: all 0.5s cubic-bezier(0.22, 1, 0.36, 1);
                }

                .artifact-card:hover {
                    background: rgba(255, 255, 255, 0.06);
                    border-color: var(--primary);
                    box-shadow: 0 20px 40px rgba(0, 0, 0, 0.4), 0 0 30px var(--primary-glow);
                }

                .artifact-card::before {
                    content: '';
                    position: absolute;
                    top: 0;
                    left: -100%;
                    width: 100%;
                    height: 100%;
                    background: linear-gradient(90deg, transparent, rgba(129, 140, 248, 0.05), transparent);
                    animation: artifact-shine 3s ease-in-out infinite;
                }

                .artifact-icon-container {
                    width: 60px;
                    height: 60px;
                    border-radius: 16px;
                    background: linear-gradient(135deg, var(--primary), var(--secondary));
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    margin-bottom: 20px;
                    box-shadow: 0 10px 30px var(--primary-glow);
                    position: relative;
                    overflow: hidden;
                }

                .artifact-icon-container::after {
                    content: '';
                    position: absolute;
                    width: 150%;
                    height: 150%;
                    background: radial-gradient(circle, rgba(255,255,255,0.3), transparent);
                    animation: artifact-rotate 3s linear infinite;
                }

                @keyframes artifact-rotate {
                    from { transform: rotate(0deg); }
                    to { transform: rotate(360deg); }
                }

                .artifact-icon {
                    font-size: 1.8rem;
                    filter: drop-shadow(0 0 10px rgba(255,255,255,0.5));
                }

                .artifact-header {
                    display: flex;
                    align-items: center;
                    gap: 12px;
                    margin-bottom: 16px;
                }

                .artifact-title {
                    font-size: 0.75rem;
                    font-weight: 800;
                    letter-spacing: 2px;
                    text-transform: uppercase;
                    color: var(--primary);
                }

                .artifact-badge {
                    display: flex;
                    align-items: center;
                    gap: 6px;
                    padding: 6px 14px;
                    background: rgba(29, 185, 84, 0.15);
                    border-radius: 100px;
                    font-size: 0.7rem;
                    font-weight: 700;
                    letter-spacing: 1px;
                    color: var(--secondary);
                    border: 1px solid rgba(29, 185, 84, 0.3);
                }

                .artifact-badge .status-dot {
                    width: 6px;
                    height: 6px;
                    background: var(--secondary);
                    border-radius: 50%;
                    box-shadow: 0 0 8px var(--secondary-glow);
                    animation: badge-pulse 1.5s ease-in-out infinite;
                }

                @keyframes badge-pulse {
                    0%, 100% { transform: scale(1); }
                    50% { transform: scale(1.3); }
                }

                .artifact-content {
                    font-size: 1.1rem;
                    line-height: 1.8;
                    color: rgba(255, 255, 255, 0.9);
                    margin-top: 16px;
                    padding-left: 8px;
                    border-left: 3px solid var(--primary);
                }

                .artifact-cursor {
                    display: inline-block;
                    width: 2px;
                    height: 1.2em;
                    background: var(--primary);
                    margin-left: 2px;
                    vertical-align: middle;
                    animation: cursor-blink 1s ease-in-out infinite;
                    box-shadow: 0 0 10px var(--primary-glow);
                }

                @keyframes cursor-blink {
                    0%, 50% { opacity: 1; }
                    51%, 100% { opacity: 0; }
                }

                .artifact-error {
                    text-align: center;
                    padding: 30px;
                    color: #ff6b6b;
                }

                .artifact-empty-state {
                    text-align: center;
                    padding: 40px 20px;
                    color: var(--text-muted);
                }

                .artifact-empty-icon {
                    font-size: 3rem;
                    margin-bottom: 16px;
                    opacity: 0.5;
                }

                /* Animation delays */
                .artifact-delay-100 > * { animation-delay: 0.1s; }
                .artifact-delay-200 > * { animation-delay: 0.2s; }
                .artifact-delay-300 > * { animation-delay: 0.3s; }
                .artifact-delay-400 > * { animation-delay: 0.4s; }

                /* Journal artifact styles */
                .journal-artifact {
                    background: linear-gradient(135deg, rgba(45, 212, 191, 0.08), rgba(129, 140, 248, 0.05));
                    border-radius: 24px;
                    padding: 30px;
                    border: 1px solid rgba(45, 212, 191, 0.2);
                    position: relative;
                }

                .journal-artifact::before {
                    content: '"';
                    position: absolute;
                    top: -10px;
                    left: 30px;
                    font-size: 8rem;
                    font-family: Georgia, serif;
                    background: linear-gradient(135deg, var(--secondary), var(--primary));
                    -webkit-background-clip: text;
                    background-clip: text;
                    -webkit-text-fill-color: transparent;
                    opacity: 0.3;
                }

                .journal-icon {
                    width: 50px;
                    height: 50px;
                    border-radius: 12px;
                    background: linear-gradient(135deg, var(--secondary), var(--primary));
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: 1.5rem;
                    margin-bottom: 20px;
                    box-shadow: 0 10px 30px rgba(45, 212, 191, 0.3);
                }

                .journal-title {
                    font-size: 0.75rem;
                    font-weight: 800;
                    letter-spacing: 2px;
                    text-transform: uppercase;
                    color: var(--secondary);
                    margin-bottom: 16px;
                }

                .journal-summary {
                    font-family: Georgia, serif;
                    font-size: 1.05rem;
                    line-height: 1.9;
                    color: rgba(255, 255, 255, 0.9);
                    text-align: left;
                }

                .journal-summary::first-letter {
                    font-size: 2.5rem;
                    float: left;
                    line-height: 1;
                    margin-right: 8px;
                    color: var(--secondary);
                    text-shadow: 0 0 20px rgba(45, 212, 191, 0.3);
                }

                /* Skeleton loading styles */
                .artifact-loading-placeholder {
                    display: flex;
                    flex-direction: column;
                    gap: 16px;
                    padding: 24px;
                }

                .skeleton-line {
                    height: 16px;
                    background: linear-gradient(90deg, rgba(255, 255, 255, 0.02), rgba(255, 255, 255, 0.08), rgba(255, 255, 255, 0.02));
                    background-size: 200% 100%;
                    animation: shimmer-lines 1.5s ease-in-out infinite;
                    border-radius: 4px;
                }

                .skeleton-line.short { width: 60%; }
                .skeleton-line.medium { width: 80%; }
                .skeleton-line.long { width: 100%; }

                @keyframes shimmer-lines {
                    from { background-position: 200% 0; }
                    to { background-position: -200% 0; }
                }
            `;

            document.head.appendChild(style);
        }

        /**
         * Ensure a DOM element exists for an artifact, creating it if necessary
         * @param {HTMLElement|string} selectorOrElement
         * @private
         */
        _ensureElementExists(selectorOrElement) {
            const id = typeof selectorOrElement === 'string' ? selectorOrElement : selectorOrElement.id;
            if (document.getElementById(id)) return;

            const container = document.getElementById('llm-insights-section');
            if (!container) return;

            const el = document.createElement('div');
            el.id = id;
            el.className = 'artifact-card artifact-delay-100';
            el.style.opacity = '0';
            el.style.animation = 'fadeInCard 0.5s ease-out forwards';

            container.insertBefore(el, container.firstChild);
        }
    }

    // Export to global scope
    window.ArtifactRenderer = ArtifactRenderer;
    window.ArtifactRegistry = ArtifactRegistry;

    // Auto-initialize when DOM is ready
    document.addEventListener('DOMContentLoaded', () => {
        const registry = ArtifactRegistry.getInstance();
        registry.init();
    });

})();

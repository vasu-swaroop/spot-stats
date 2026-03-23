/**
 * Session Intent Artifact Plugin
 * Renders LLM session intent analysis as a visual card
 */

(function() {
    'use strict';

    /**
     * Session Intent Artifact Renderer
     * Displays classification and intent text with animated styling
     */
    class SessionIntentArtifact extends window.ArtifactRenderer {
        constructor(elementId, config = {}) {
            super(elementId || 'llm-intent', config);
            this.classificationIcons = {
                'working': '💼',
                'relaxing': '🧘',
                'emotional': '❤️',
                'exploration': '🔍',
                'energy': '⚡',
                'background': '🎵'
            };
        }

        /**
         * Check if data is suitable for rendering
         * @param {*} data - The session intent data object
         * @returns {boolean}
         */
        canRender(data) {
            const element = this.getElement();
            return !!(data && (data.intent || data.classification) && element);
        }

        /**
         * Render the session intent card
         * @param {*} data - Session intent data with 'intent' and 'classification' fields
         * @protected
         */
        async _doRender(data, element) {
            const classification = data.classification || 'unknown';
            const intentText = data.intent || 'Awaiting neural analysis...';

            const icon = this.classificationIcons[classification] || '🤖';
            const displayName = classification.replace(/_/g, ' ').toUpperCase();

            element.innerHTML = `
                <div class="artifact-card artifact-delay-100" style="opacity: 0; animation: fadeInCard 0.5s ease-out forwards;">
                    <div class="artifact-icon-container">
                        <span class="artifact-icon">${icon}</span>
                    </div>
                    <div class="artifact-header">
                        <span class="artifact-title">SESSION INTENT</span>
                        <span class="artifact-badge">
                            <span class="status-dot"></span>
                            ${displayName}
                        </span>
                    </div>
                    <div class="artifact-content">${this._escapeHtml(intentText)}</div>
                </div>
            `;
        }

        /**
         * Escape HTML to prevent XSS
         * @param {string} text
         * @returns {string}
         * @private
         */
        _escapeHtml(text) {
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }
    }

    /**
     * Classification Ring Renderer
     * Displays a compact classification tag as a ring visualization
     */
    class ClassificationRing extends window.ArtifactRenderer {
        constructor(elementId, config = {}) {
            super(elementId || 'llm-classification-tag', config);
            this.classificationIcons = {
                'working': '💼',
                'relaxing': '🧘',
                'emotional': '❤️',
                'exploration': '🔍',
                'energy': '⚡',
                'background': '🎵'
            };
        }

        /**
         * Check if classification is available
         * @param {*} data
         * @returns {boolean}
         */
        canRender(data) {
            return !!(data && data.classification && this.getElement());
        }

        /**
         * Render the classification ring visualization
         * @param {*} data - Data with 'classification' field
         * @protected
         */
        async _doRender(data, element) {
            const classification = data.classification;
            const icon = this.classificationIcons[classification] || '🤖';
            const displayName = classification.replace(/_/g, ' ').toUpperCase();

            element.innerHTML = `
                <div class="classification-ring">
                    <div class="classification-icon">${icon}</div>
                    <div class="classification-text">
                        <div class="classification-label">Current Intent</div>
                        <div class="classification-value">${displayName}</div>
                    </div>
                </div>
            `;
            element.classList.remove('hidden');
        }
    }

    // Export classes
    window.SessionIntentArtifact = SessionIntentArtifact;
    window.ClassificationRing = ClassificationRing;

})();

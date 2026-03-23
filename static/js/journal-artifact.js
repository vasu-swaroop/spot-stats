/**
 * Neural Journal Artifact Plugin
 * Renders LLM-generated journal summaries as a formatted reading card
 */

(function() {
    'use strict';

    /**
     * Neural Journal Artifact Renderer
     * Displays listening history synthesis in an elegant journal-style format
     */
    class NeuralJournalArtifact extends window.ArtifactRenderer {
        constructor(elementId, config = {}) {
            super(elementId || 'llm-journal', config);
        }

        /**
         * Check if data is suitable for rendering
         * @param {*} data - The journal data object
         * @returns {boolean}
         */
        canRender(data) {
            const element = this.getElement();
            return !!(data && (data.summary || data.intel_text) && element);
        }

        /**
         * Render the neural journal card
         * @param {*} data - Journal data with 'summary' field
         * @protected
         */
        async _doRender(data, element) {
            let journalText = data.summary || data.intel_text || 'Synthesizing your listening history. ..';

            // Clean up markdown-style bullets for better readability
            journalText = journalText.replace(/^\s*[-*]\s*/gm, '');

            element.innerHTML = `
                <div class="journal-artifact artifact-delay-200" style="opacity: 0; animation: fadeInCard 0.6s ease-out forwards;">
                    <div class="journal-icon">📔</div>
                    <div class="journal-title">NEURAL JOURNAL</div>
                    <div class="journal-summary">${this._escapeHtml(journalText)}</div>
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

    // Export class
    window.NeuralJournalArtifact = NeuralJournalArtifact;

})();

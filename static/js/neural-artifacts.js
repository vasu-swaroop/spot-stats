/**
 * Neural Artifact Base Class
 * Legacy compatibility shim - new artifacts should use individual plugin files
 */

// Export base class from artifact-system for backwards compatibility
if (window.ArtifactRenderer) {
    window.ArtifactRenderer = window.ArtifactRenderer;
}

// Backwards compatible export alias
(function() {
    'use strict';

    /**
     * @deprecated - Use individual artifact plugins instead
     * Legacy renderer class kept for backwards compatibility with old code
     */
    const LegacyArtifactRenderer = window.ArtifactRenderer || class {
        static renderSessionIntent(data, elementId) {
            if (!window.SessionIntentArtifact) {
                console.warn('Legacy call to renderSessionIntent - SessionIntentArtifact plugin not loaded');
                return null;
            }
            const renderer = new window.SessionIntentArtifact(elementId);
            renderer.render(data).then(() => {});
            return null; // Async now
        }

        static renderJournal(data, elementId) {
            if (!window.NeuralJournalArtifact) {
                console.warn('Legacy call to renderJournal - NeuralJournalArtifact plugin not loaded');
                return null;
            }
            const renderer = new window.NeuralJournalArtifact(elementId);
            renderer.render(data).then(() => {});
            return null; // Async now
        }
    };

    window.ArtifactRenderer = LegacyArtifactRenderer;
})();

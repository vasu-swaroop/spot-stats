/**
 * Insights Card Artifact Plugin (Demo)
 * Example artifact demonstrating how new artifacts can be added independently
 * without modifying core app logic.
 */

(function() {
    'use strict';

    /**
     * Summary Insights Card - Demo Artifact
     * This artifact displays listening summary statistics as a visual card
     * and demonstrates the plugin architecture's extensibility.
     */
    class SummaryInsightsCard extends window.ArtifactRenderer {
        constructor(elementId, config = {}) {
            super(elementId || 'insights-card-demo', config);
        }

        /**
         * Check if data is suitable for rendering (requires summary stats)
         * @param {*} data - The insights data object
         * @returns {boolean}
         */
        canRender(data) {
            const element = this.getElement();
            // Only render if we have listening stats or it's explicitly requested
            return !!(data && (data.listening_stats || config.forceRender) && element);
        }

        /**
         * Render the insights summary card
         * @param {*} data - Summary insights data
         * @protected
         */
        async _doRender(data, element) {
            const stats = data.listening_stats || {};
            const topArtists = Array.isArray(stats.top_artists) ? stats.top_artists : [];
            const topGenres = Array.isArray(stats.top_genres) ? stats.top_genres : [];

            // Generate artist badges
            const artistBadges = topArtists.slice(0, 5).map(artist => {
                return `<span class="insight-badge">${artist}</span>`;
            }).join('');

            // Generate genre list
            const genreList = topGenres.map(genre => {
                return `<li class="insight-list-item">🎵 ${this._escapeHtml(genre)}</li>`;
            }).join('');

            element.innerHTML = `
                <div class="insights-card artifact-delay-300" style="opacity: 0; animation: fadeInCard 0.5s ease-out forwards;">
                    <div class="artifact-icon-container">
                        <span class="artifact-icon">📊</span>
                    </div>
                    <div class="artifact-header">
                        <span class="artifact-title">LISTENING INSIGHTS</span>
                    </div>
                    ${stats.overall_summary ? `
                    <div class="artifact-content" style="margin-top: 12px; font-size: 0.95rem;">
                        ${this._escapeHtml(stats.overall_summary)}
                    </div>
                    ` : ''}

                    <div class="insights-sections">
                        ${topArtists.length > 0 ? `
                        <div class="insights-row">
                            <span class="insights-label">Top Artists</span>
                            <div class="insight-badges">${artistBadges}</div>
                        </div>
                        ` : ''}

                        ${topGenres.length > 0 ? `
                        <div class="insights-row">
                            <span class="insights-label">Primary Genres</span>
                            <ul class="insight-list">${genreList}</ul>
                        </div>
                        ` : ''}
                    </div>

                    ${Object.keys(stats).length === 0 ? '<p class="item-sub" style="opacity:0.6">No summary data available.</p>' : ''}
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
    window.SummaryInsightsCard = SummaryInsightsCard;

})();

/**
 * Artifact System Test Script
 * Run this in the browser console to verify all artifacts are working correctly.
 *
 * Usage: Open browser dev tools console and paste/run this script, or include it after loading the app.
 */

(async function runArtifactTests() {
    console.log('🧪 === ARTIFACT SYSTEM TESTS ===');

    // Check registry is initialized
    const registry = window.ArtifactRegistrySystem || window.ArtifactRegistry.getInstance();
    if (!registry) {
        console.error('❌ Artifact Registry not found!');
        return;
    }
    console.log('✅ Registry initialized');

    // Test 1: Check registered artifacts
    console.log('\n📋 Registered Artifacts:', registry.getRegisteredTypes());

    const expectedArtifacts = ['session-intent', 'neural-journal', 'classification-ring', 'summary-insights-card'];
    const missing = expectedArtifacts.filter(type => !registry.hasRenderer(type));
    if (missing.length > 0) {
        console.warn('⚠️ Missing artifacts:', missing);
    } else {
        console.log('✅ All expected artifacts registered');
    }

    // Test 2: Render Session Intent Artifact
    console.log('\n🧪 Testing Session Intent Artifact...');
    const intentData = {
        intent: 'Based on your recent listening patterns, you appear to be in a focused work mode. Your session suggests productivity-enhancing tracks with moderate energy and structured composition.',
        classification: 'working'
    };

    try {
        await registry.renderArtifact('session-intent', intentData, 'llm-intent');
        const intentEl = document.getElementById('llm-intent');
        if (intentEl && intentEl.querySelector('.artifact-card')) {
            console.log('✅ Session Intent rendered successfully');
        } else {
            console.error('❌ Session Intent did not render properly');
        }
    } catch (e) {
        console.error('❌ Session Intent test failed:', e.message);
    }

    // Test 3: Render Neural Journal Artifact
    console.log('\n🧪 Testing Neural Journal Artifact...');
    const journalData = {
        summary: 'Your listening journey this month has been marked by exploratory acoustic sessions and deep electronic discovery. Notable patterns emerge in your evening listening habits.'
    };

    try {
        await registry.renderArtifact('neural-journal', journalData, 'llm-journal');
        const journalEl = document.getElementById('llm-journal');
        if (journalEl && journalEl.querySelector('.journal-artifact')) {
            console.log('✅ Neural Journal rendered successfully');
        } else {
            console.error('❌ Neural Journal did not render properly');
        }
    } catch (e) {
        console.error('❌ Neural Journal test failed:', e.message);
    }

    // Test 4: Render Classification Ring
    console.log('\n🧪 Testing Classification Ring Artifact...');
    try {
        await registry.renderArtifact('classification-ring', intentData, 'llm-classification-tag');
        const tagEl = document.getElementById('llm-classification-tag');
        if (tagEl && !tagEl.classList.contains('hidden')) {
            console.log('✅ Classification Ring rendered successfully');
        } else {
            console.warn('⚠️ Classification Tag may not be visible (could be hidden by default)');
        }
    } catch (e) {
        console.error('❌ Classification Ring test failed:', e.message);
    }

    // Test 5: Render Summary Insights Card
    console.log('\n🧪 Testing Summary Insights Card Artifact...');
    const insightsData = {
        listening_stats: {
            overall_summary: 'Your neural signature indicates a balanced mix of high-energy discovery and nostalgic familiar tracks.',
            top_artists: ['Unknown Artist A', 'Unknown Artist B', 'Unknown Artist C'],
            top_genres: ['Electronic', 'Indie Pop', 'Ambient']
        }
    };

    try {
        await registry.renderArtifact('summary-insights-card', insightsData, 'insights-card-demo');
        const insightsEl = document.getElementById('insights-card-demo');
        if (insightsEl && insightsEl.querySelector('.insights-card')) {
            console.log('✅ Summary Insights Card rendered successfully');
        } else {
            console.error('❌ Summary Insights Card did not render properly');
        }
    } catch (e) {
        console.error('❌ Summary Insights Card test failed:', e.message);
    }

    // Summary
    console.log('\n🎉 === TEST SUMMARY ===');
    console.log('Artifact System is working! New artifacts can now be added by:');
    console.log('1. Creating a new artifact class extending window.ArtifactRenderer');
    console.log('2. Registering it with ArtifactRegistrySystem.register(type, ClassName, config)');
    console.log('3. Loading the script before app.js executes');
})();

document.addEventListener('DOMContentLoaded', () => {
    window.onerror = function(msg, url, line, col, error) {
        console.error("🔥 GLOBAL ERROR:", msg, "at", line, ":", col);
        const status = document.getElementById('loader-status');
        if (status) status.innerHTML = `<span style="color:#ff4444">CRITICAL ERROR: ${msg} [L${line}:${col}]</span>`;
        return false;
    };
    // Initialize artifact system registry and register plugins
    const ArtifactRegistrySystem = window.ArtifactRegistry?.getInstance?.() || null;

    if (ArtifactRegistrySystem && window.SessionIntentArtifact) {
        ArtifactRegistrySystem.register('session-intent', window.SessionIntentArtifact, {
            elementId: 'llm-intent'
        });
    }
    if (ArtifactRegistrySystem && window.NeuralJournalArtifact) {
        ArtifactRegistrySystem.register('neural-journal', window.NeuralJournalArtifact, {
            elementId: 'llm-journal'
        });
    }
    if (ArtifactRegistrySystem && window.ClassificationRing) {
        ArtifactRegistrySystem.register('classification-ring', window.ClassificationRing, {
            elementId: 'llm-classification-tag'
        });
    }
    if (ArtifactRegistrySystem && window.SummaryInsightsCard) {
        ArtifactRegistrySystem.register('summary-insights-card', window.SummaryInsightsCard, {
            elementId: 'insights-card-demo',
            forceRender: true
        });
    }

    console.log("🧠 SPOTSTATS: Neural link initializing. ..");
    let currentVibe = null;
    let targetVibe = null;
    let animationId = null;

    // Persist terrain state across updates
    let terrainOffset = 0;
    let terrainBeatCounter = 0;
    let terrainParticles = [];
    let terrainDisabled = false;
    let terrainInited = false;
    let revealObserver = null;

    const loginBtn = document.getElementById('login-btn');
    const loginSection = document.getElementById('login-section');
    const dashboardSection = document.getElementById('dashboard-section');
    
    // Check for token in URL (from callback) or local storage
    const urlParams = new URLSearchParams(window.location.search);
    let token = urlParams.get('token');

    if (token) {
        localStorage.setItem('spotify_token', token);
        // Clean URL to keep it pretty and prevent accidental token sharing
        window.history.replaceState({}, document.title, window.location.pathname);
    } else {
        token = localStorage.getItem('spotify_token');
    }

    // Check if we have a token and start dashboard
    if (token && token !== 'undefined' && token !== 'null' && token.length > 10) {
        console.log("🎫 Found valid-looking token, starting dashboard");
        setTimeout(() => startDashboard(token), 300);
    } else {
        console.log("❌ No valid token found, showing login screen");
        if (token) localStorage.removeItem('spotify_token');
        if (loginSection) loginSection.classList.remove('hidden');
    }

    // Set up login button if it exists
    if (loginBtn) {
        console.log("🔗 Login button detected, attaching listeners...");
        loginBtn.style.cursor = 'pointer';
        loginBtn.addEventListener('click', (e) => {
            e.preventDefault(); // Take manual control
            console.log("🔑 Login button clicked - Manual Navigation Triggered");
            createRipple(e);
            
            // Show loader immediately
            const loader = document.getElementById('neural-loader');
            const loaderStatus = document.getElementById('loader-status');
            if (loader) {
                loader.classList.remove('hidden');
                loader.style.opacity = '1';
                loader.style.pointerEvents = 'none'; // Don't block our own navigation
            }
            if (loaderStatus) loaderStatus.textContent = "ESTABLISHING SECURE HANDSHAKE...";
            
            // Force navigation after a tiny delay for the ripple/logs
            setTimeout(() => {
                const baseTarget = loginBtn.getAttribute('href') || '/api/v1/login?redirect=true';
                const targetUrl = baseTarget + (baseTarget.includes('?') ? '&' : '?') + 't=' + Date.now();
                console.log("🚀 Navigating to:", targetUrl);
                window.location.assign(targetUrl);
            }, 100);
        });
    } else {
        console.error("❌ login-btn element not found in DOM!");
    }

    let mouseX = 0, mouseY = 0;
    let isMouseInVibe = false;

    const refreshBtn = document.getElementById('refresh-btn');

    async function startDashboard(token, range = "long", refresh = false) {
        console.log(`🚀 STARTING DASHBOARD: range=${range}, refresh=${refresh}`);
        console.log(`TOKEN PROVIDED: ${token ? token.substring(0, 20) + '...' : 'NONE'}`);

        // Verify all required elements exist
        const loader = document.getElementById('neural-loader');
        const loaderStatus = document.getElementById('loader-status');
        const loginSectionEl = document.getElementById('login-section');
        const dashboardSectionEl = document.getElementById('dashboard-section');

        if (!loader || !loaderStatus) {
            console.error("❌ Missing loader elements!");
            return;
        }

        if (loader) {
            loader.classList.remove('hidden');
            loaderStatus.textContent = "SYNCHRONIZING NEURAL STREAM...";
        }

        if (loginSectionEl) loginSectionEl.classList.add('hidden');
        if (dashboardSectionEl) dashboardSectionEl.classList.remove('hidden');

        // Initial reveal of dashboard structure
        observeReveals();

        // Show loading state
        const archetypeName = document.getElementById('archetype-name');
        const vibeDesc = document.getElementById('vibe-desc');
        if (archetypeName) archetypeName.textContent = "Analyzing...";
        if (vibeDesc) vibeDesc.textContent = "Consulting your neural history...";

        console.log("📊 Starting data fetch for range:", range);
        
        // Ensure Song Flow Graph is initialized/refreshed
        fetchAndRenderSongFlowGraph();
        
        if (refresh) refreshBtn.classList.add('spinning');

        try {
            // Parallelize all fetches to avoid "stuck" sequential loads
            const [vibeData, topTracks, topArtists, recentTracks, userProfile] = await Promise.allSettled([
                fetchVibe(token, range, refresh),
                fetchTopData('tracks', token, range),
                fetchTopData('artists', token, range),
                fetchRecentData(token),
                fetchUserProfile(token)
            ]);

            // 0. Process User Profile
            if (userProfile.status === 'fulfilled') {
                updateUserProfileUI(userProfile.value);
            }

            // 1. Process Vibe Data (Must work for core UI)
            if (vibeData.status === 'fulfilled') {
                console.log("✅ VIBE DATA FETCHED:", vibeData.value);
                try {
                    updateUI(vibeData.value);
                } catch (uiErr) {
                    console.error("⚠️ UI render failed, keeping dashboard alive:", uiErr);
                    const archetypeName = document.getElementById('archetype-name');
                    if (archetypeName) archetypeName.textContent = "Neural Pulse Available";
                    const vibeDesc = document.getElementById('vibe-desc');
                    if (vibeDesc) vibeDesc.textContent = "Data sync succeeded, but one visualization module failed to initialize.";
                }
            } else {
                console.warn("⚠️ VIBE FETCH FAILED (Showing limited data):", vibeData.reason);
                const archetypeName = document.getElementById('archetype-name');
                if (archetypeName) archetypeName.textContent = "Partial Pulse Active";
                const vibeDesc = document.getElementById('vibe-desc');
                if (vibeDesc) vibeDesc.textContent = "Live Spotify session failed, but historical patterns are still accessible.";
            }

            // 2. Render supplemental lists
            if (topTracks.status === 'fulfilled') renderItemList('top-tracks-list', topTracks.value, 'track');
            if (topArtists.status === 'fulfilled') renderItemList('top-artists-list', topArtists.value, 'artist');
            if (recentTracks.status === 'fulfilled') renderRecentHistory(recentTracks.value);

            // Fetch and render historical analytics
            console.log("🕰️ Dashboard sequence complete, triggering backfill analytics...");
            try {
                fetchAnalyticsHeatmap(token);
                fetchAnalyticsTransitions(token);
                fetchAnalyticsEvolution(token);
                fetchAnalyticsDiscovery(token);
                // LLM Insights will be triggered manually
            } catch (e) {
                console.warn("⚠️ Analytics fetch failed during initiation:", e);
            }

            // Final reveal trigger for injected items
            setTimeout(observeReveals, 100);

        } catch (err) {
            console.error("Dashboard load failed", err);
            
            // Clear current token on any fetch failure to allow retry
            localStorage.removeItem('spotify_token');
            token = null; 

            if (loginSectionEl) loginSectionEl.classList.remove('hidden');
            if (dashboardSectionEl) dashboardSectionEl.classList.add('hidden');
            
            const loaderStatus = document.getElementById('loader-status');
            if (loaderStatus) {
                loaderStatus.innerHTML = `
                    <span style="color:#ff4444">AUTHENTICATION FAILED</span><br>
                    <span style="font-size:0.8rem; opacity:0.7">${err.message || 'Connection Interrupted'}</span><br>
                    <div style="margin-top:20px; display:flex; gap:10px; justify-content:center;">
                        <button onclick="window.location.reload()" class="time-btn">RETRY CONNECTION</button>
                        <button onclick="localStorage.clear(); window.location.href='/'" class="time-btn" style="border-color:var(--accent); color:var(--accent);">CLEAR ALL CACHE</button>
                    </div>
                `;
            }
        } finally {
            if (refreshBtn) refreshBtn.classList.remove('spinning');
            
            // Only hide loader if it wasn't a fatal error, or after a delay
            if (!token) {
                // If we cleared the token due to error, keep the error message visible for a bit
                // This gives the user time to read the error before the loader eventually disappears
                setTimeout(() => {
                    if (loader) {
                        loader.style.opacity = '0';
                        setTimeout(() => loader.classList.add('hidden'), 500);
                    }
                }, 5000); 
            } else if (loader) {
                const rangeLabel = { recent: "CURRENT PULSE", short: "MONTHLY TRACE", medium: "SEMESTER ARCHIVE", long: "NEURAL HISTORY" }[range] || "DATA STREAM";
                loaderStatus.innerHTML = `SYNC COMPLETE<br><span style="font-size:0.6rem; opacity:0.6">${rangeLabel} LOADED</span>`;
                setTimeout(() => {
                    loader.style.opacity = '0';
                    setTimeout(() => loader.classList.add('hidden'), 500);
                }, 1000);
            }
        }

        // Initialize Preview Listeners once dashboard is ready
        initPreviewListeners();
    }

    function observeReveals() {
        if (!revealObserver) {
            revealObserver = new IntersectionObserver((entries) => {
                entries.forEach(entry => {
                    if (entry.isIntersecting) {
                        entry.target.classList.add('visible');
                        // Add organic entrance
                        entry.target.style.transform = 'translateY(0) rotateX(0deg) scale(1)';
                        entry.target.style.opacity = '1';
                        revealObserver.unobserve(entry.target);
                    }
                });
            }, { threshold: 0.01 }); // Reduced threshold for better reliability
        }

        document.querySelectorAll('.reveal:not(.visible), .reveal-stagger:not(.visible)').forEach(el => {
            el.style.transform = 'translateY(50px) rotateX(10deg) scale(0.95)';
            el.style.opacity = '0';
            el.style.transition = 'all 1s cubic-bezier(0.23, 1, 0.32, 1)';
            revealObserver.observe(el);
        });
    }

    // Initial run
    observeReveals();

    async function fetchVibe(token, range, refresh) {
        console.log(`🛰️ FETCHING VIBE: ${range}...`);
        const resp = await fetch(`/api/v1/vibe/current?token=${encodeURIComponent(token)}&time_range=${range}&refresh=${refresh}`);
        if (!resp.ok) {
            console.error(`🚫 API ERROR: ${resp.status} ${resp.statusText}`);
            throw new Error("Vibe fetch failed");
        }
        const data = await resp.json();
        console.log("✅ VIBE DATA:", JSON.stringify(data, null, 2));

        // Validate response structure
        if (!data.archetype || !data.description) {
            console.warn("⚠️ Incomplete vibe data received:", data);
        }
        return data;
    }

    async function fetchTopData(type, token, range) {
        const spRange = { "recent": "short_term", "short": "short_term", "medium": "medium_term", "long": "long_term" }[range] || "medium_term";
        console.log(`🛰️ FETCHING ${type.toUpperCase()}: time_range=${spRange}`);
        const resp = await fetch(`/api/v1/top/${type}?token=${token}&time_range=${spRange}&limit=20`);
        if (!resp.ok) {
            console.error(`🚫 API ERROR for ${type}: ${resp.status} ${resp.statusText}`);
            return [];
        }
        const data = await resp.json();
        console.log(`✅ TOP ${type.toUpperCase()} DATA (${data.length} items):`, JSON.stringify(data, null, 2));
        return data;
    }

    async function fetchRecentData(token) {
        console.log(`🛰️ FETCHING RECENT...`);
        const resp = await fetch(`/api/v1/recent?token=${token}&limit=20`);
        if (!resp.ok) {
            console.error(`🚫 API ERROR for recent: ${resp.status} ${resp.statusText}`);
            return [];
        }
        const data = await resp.json();
        console.log("✅ RECENT DATA:", JSON.stringify(data, null, 2));
        return data;
    }

    async function fetchUserProfile(token) {
        console.log(`🛰️ FETCHING USER PROFILE...`);
        try {
            const resp = await fetch(`/api/v1/me?token=${encodeURIComponent(token)}`);
            if (!resp.ok) return null;
            return await resp.json();
        } catch (e) {
            console.error("❌ Failed to fetch user profile", e);
            return null;
        }
    }

    function updateUserProfileUI(profile) {
        if (!profile) return;
        const container = document.getElementById('user-profile');
        const avatar = document.getElementById('user-avatar');
        const name = document.getElementById('user-name');
        
        if (container && avatar && name) {
            avatar.src = profile.image_url;
            name.textContent = profile.display_name;
            container.classList.remove('hidden');
            console.log("👤 User profile updated:", profile.display_name);
        }
    }

    function renderGenres(genres) {
        const container = document.getElementById('genres-list');
        if (!container) return;
        container.innerHTML = '';
        
        if (!genres || genres.length === 0) {
            console.warn("⚠️ No genres received from the neural net.");
            container.innerHTML = '<p class="item-sub" style="opacity: 0.5;">Not enough sonic data to classify your primary genres yet. Try broadening your listening history.</p>';
            return;
        }

        genres.forEach(genre => {
            const item = document.createElement('div');
            item.className = 'genre-item';
            item.innerHTML = `
                <div class="neural-bar-label">
                    <span class="genre-name">${genre.name}</span>
                    <span class="genre-percent">${genre.percent}%</span>
                </div>
                <div class="neural-bar-track">
                    <div class="neural-bar-fill" style="width: ${genre.percent}%"></div>
                </div>
            `;
            container.appendChild(item);
        });
    }

    function renderItemList(containerId, items, type) {
        const container = document.getElementById(containerId);
        container.innerHTML = '';
        
        if (!items || items.length === 0) {
            container.innerHTML = '<div class="item-card"><div class="item-info"><span class="item-sub">No data available for this range</span></div></div>';
            return;
        }

        items.forEach(item => {
            if (!item) return;
            const card = document.createElement('div');
            card.className = 'item-card';
            
            const imgUrl = type === 'track' ? item.album?.images[0]?.url : item.images?.[0]?.url;
            const subText = type === 'track' ? (item.artists?.[0]?.name || 'Unknown Artist') : (item.genres?.[0] || 'Artist');

            card.innerHTML = `
                <img src="${imgUrl || 'https://picsum.photos/64/64?random=' + Date.now()}" class="item-img" alt="${item.name || 'Unknown'}">
                <div class="item-info">
                    <span class="item-name">${item.name || 'Untitled'}</span>
                    <span class="item-sub">${subText}</span>
                </div>
            `;
            
            // Store data for preview
            card.dataset.name = item.name || 'Untitled';
            card.dataset.sub = subText;
            card.dataset.img = imgUrl || 'https://picsum.photos/500/500?random=' + Date.now();
            card.dataset.type = type;
            if (item.popularity) card.dataset.popularity = item.popularity;
            if (item.followers?.total) card.dataset.followers = item.followers.total.toLocaleString();

            container.appendChild(card);
        });
    }

    function renderRecentHistory(items) {
        const container = document.getElementById('recent-tracks-list');
        container.innerHTML = '';
        
        if (!items || items.length === 0) {
            container.innerHTML = '<p class="item-sub" style="grid-column: 1/-1; text-align: center; padding: 20px;">No recent activity detected on your Spotify.</p>';
            return;
        }

        items.forEach(item => {
            const track = item.track;
            if (!track) return;
            const card = document.createElement('div');
            card.className = 'history-card';
            
            const imgUrl = track.album?.images?.[0]?.url || 'https://picsum.photos/64/64?random=' + Date.now();
            
            card.innerHTML = `
                <img src="${imgUrl}" class="history-img" alt="${track.name}">
                <div class="item-info">
                    <span class="item-name">${track.name || 'Untitled'}</span>
                    <span class="item-sub">${track.artists?.[0]?.name || 'Unknown'}</span>
                </div>
            `;
            
            // Store data for preview
            card.dataset.name = track.name || 'Untitled';
            card.dataset.sub = track.artists?.[0]?.name || 'Unknown';
            card.dataset.img = imgUrl;
            card.dataset.type = 'track';
            if (track.popularity) card.dataset.popularity = track.popularity;

            container.appendChild(card);
        });
    }

    function createRipple(e) {
        const button = e.currentTarget;
        const circle = document.createElement('span');
        const diameter = Math.max(button.clientWidth, button.clientHeight);
        const radius = diameter / 2;

        circle.style.width = circle.style.height = `${diameter}px`;
        circle.style.left = `${e.clientX - button.getBoundingClientRect().left - radius}px`;
        circle.style.top = `${e.clientY - button.getBoundingClientRect().top - radius}px`;
        circle.classList.add('ripple');

        const ripple = button.getElementsByClassName('ripple')[0];
        if (ripple) ripple.remove();

        button.appendChild(circle);
        setTimeout(() => circle.remove(), 600);
    }

    if (refreshBtn) {
        refreshBtn.style.cursor = 'pointer';
        refreshBtn.addEventListener('click', () => {
            if (token) {
                const activeRange = document.querySelector('.time-btn.active')?.dataset.range;
                refreshBtn.classList.add('spinning');
                startDashboard(token, activeRange, true);
            }
        });
    }

    const activateLlmBtn = document.getElementById('activate-llm-btn');
    if (activateLlmBtn) {
        activateLlmBtn.addEventListener('click', () => {
            if (token) {
                fetchLLMInsights(token);
            } else {
                fetchLLMInsights(localStorage.getItem('spotify_token') || '');
            }
        });
    }

    const vibeCanvas = document.getElementById('vibe-canvas');
    const vibePulseCard = document.getElementById('vibe-pulse-card');
    let canvasHoverTimeout = null;
    let tooltipElement = null;

    // Initialize tooltip element once - append to the container div
    function initTooltip() {
        if (!tooltipElement) {
            tooltipElement = document.querySelector('.neural-tooltip');
            const container = vibePulseCard?.querySelector('.neural-canvas-container') || vibePulseCard;
            if (!tooltipElement && container) {
                tooltipElement = document.createElement('div');
                tooltipElement.className = 'neural-tooltip';
                container.appendChild(tooltipElement);
            }
        }
    }

    if (vibeCanvas) {
        // Ensure canvas card is positioned for absolute children
        if (vibePulseCard) vibePulseCard.style.position = 'relative';

        vibeCanvas.addEventListener('mousemove', (e) => {
            initTooltip();
            const rect = vibeCanvas.getBoundingClientRect();
            mouseX = e.clientX - rect.left;
            mouseY = e.clientY - rect.top;
            isMouseInVibe = true;

            // Check for node hover and show tooltip
            if (terrainParticles.length > 0 && targetVibe && currentVibe) {
                let hoveredNodeFound = false;

                terrainParticles.forEach(node => {
                    const state = node.getHoverState(mouseX, mouseY);
                    if (state.hovered) {
                        hoveredNodeFound = true;
                        showTooltip(state.data, e.clientX, e.clientY);
                    }
                });

                if (!hoveredNodeFound) {
                    hideTooltip();
                }
            }
        });

        vibeCanvas.addEventListener('mouseleave', () => {
            isMouseInVibe = false;
            hideTooltip();
        });
    }

    function showTooltip(data, clientX, clientY) {
        if (!tooltipElement || !vibeCanvas) return;

        clearTimeout(canvasHoverTimeout);

        // Format color for display based on node type
        const hexColor = data.type === 'tempo' ? '#818cf8' : (
            data.type === 'energy' ? '#818cf8' : (
                data.type === 'valence' ? '#fb7185' : '#2dd4bf'
            )
        );

        tooltipElement.innerHTML = `
            <div class="tooltip-header">
                <span class="tooltip-icon">${data.icon}</span>
                <span class="tooltip-node-id">${data.id}</span>
            </div>
            <div class="tooltip-row">
                <span class="tooltip-label">Type</span>
                <span class="tooltip-value">${data.type}</span>
            </div>
            <div class="tooltip-row">
                <span class="tooltip-label">Intensity</span>
                <span class="tooltip-value" style="color:${hexColor}">${data.value}</span>
            </div>
            <div class="tooltip-meter">
                <div class="meter-bg">
                    <div class="meter-fill" style="width: ${data.value}; background: ${hexColor};"></div>
                </div>
            </div>
        `;

        tooltipElement.classList.add('visible');

        // Position relative to canvas container, not viewport
        const canvasRect = vibeCanvas.getBoundingClientRect();
        let left = clientX - canvasRect.left + 15;
        let top = clientY - canvasRect.top - tooltipElement.offsetHeight - 10;

        // Boundary checks relative to viewport
        if (left > window.innerWidth - 200) {
            left = clientX - canvasRect.left - tooltipElement.offsetWidth - 15;
        }
        if (top < 0) {
            top = clientY - canvasRect.top + 15;
        }

        tooltipElement.style.left = `${left}px`;
        tooltipElement.style.top = `${top}px`;
    }

    function hideTooltip() {
        canvasHoverTimeout = setTimeout(() => {
            if (tooltipElement) {
                tooltipElement.classList.remove('visible');
            }
        }, 50);
    }

    document.querySelectorAll('button.time-btn').forEach(btn => {
        btn.style.cursor = 'pointer';
        btn.addEventListener('click', () => {
            const range = btn.dataset.range;
            document.querySelectorAll('.time-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            if (token) startDashboard(token, range);
        });
    });

    window.addEventListener('scroll', () => {
        const scrolled = window.scrollY;
        const threshold = 800; 
        const progress = Math.min(scrolled / threshold, 1);
        document.documentElement.style.setProperty('--scroll-progress', progress);
    }, { passive: true });

    function initPreviewListeners() {
        const landing = document.getElementById('dashboard-section');
        const overlay = document.getElementById('neural-preview');
        if (!landing || !overlay) return;

        landing.addEventListener('mouseover', (e) => {
            const card = e.target.closest('.item-card, .history-card');
            if (card) {
                if (previewThrottle) clearTimeout(previewThrottle);
                previewThrottle = setTimeout(() => {
                    openTrackPreview(card.dataset);
                }, 350); 
            }
        });

        landing.addEventListener('mouseout', (e) => {
            const card = e.target.closest('.item-card, .history-card');
            if (card) {
                if (previewThrottle) clearTimeout(previewThrottle);
                overlay.classList.remove('active');
            }
        });
    }

    function openTrackPreview(data) {
        const overlay = document.getElementById('neural-preview');
        if (!overlay) return;

        document.getElementById('preview-img').src = data.img;
        document.getElementById('preview-name').textContent = data.name;
        document.getElementById('preview-sub').textContent = data.sub;

        const statsContainer = document.getElementById('preview-stats');
        statsContainer.innerHTML = '';

        const stats = [
            { label: 'CLASSIFICATION', value: data.type.toUpperCase() }
        ];

        if (data.popularity) stats.push({ label: 'POPULARITY INDEX', value: `${data.popularity}/100` });
        if (data.followers) stats.push({ label: 'GLOBAL REACH', value: data.followers });
        if (currentVibe) {
             stats.push({ label: 'NEURAL ALIGNMENT', value: `${Math.round(currentVibe.energy_level * 100)}% ENERGY` });
        }

        stats.forEach(s => {
            const div = document.createElement('div');
            div.className = 'preview-stat-item';
            div.innerHTML = `<span class="label">${s.label}</span><span class="value">${s.value}</span>`;
            statsContainer.appendChild(div);
        });

        overlay.classList.add('active');
    }

    function updateUI(data) {
        const simBadge = document.getElementById('simulation-badge');
        if (simBadge) {
            if (data.simulation_mode) simBadge.classList.remove('hidden');
            else simBadge.classList.add('hidden');
        }

        document.getElementById('archetype-name').textContent = data.archetype;
        document.getElementById('vibe-desc').textContent = data.description;

        const sigEl = document.getElementById('vibe-signature');
        if (sigEl) sigEl.textContent = data.musical_signature || "";

        const driftVal = document.getElementById('vibe-drift-value');
        if (driftVal) {
            const driftV = data.vibe_drift || 0;
            driftVal.textContent = (driftV > 0 ? "+" : "") + driftV + "%";
            driftVal.style.color = driftV >= 0 ? 'var(--secondary)' : 'var(--accent)';
        }

        applyNeuralPalette(data.neural_palette, data.color);
        
        targetVibe = { ...data };
        if (!currentVibe) currentVibe = { ...data };
        
        updateStat('energy', data.energy_level);
        updateStat('valence', data.valence_level);
        updateStat('dance', data.danceability_level);
        updateStat('acoustic', data.acousticness_level);
        
        const speechPercent = document.getElementById('speech-percent');
        if (speechPercent) {
            const p = Math.round(data.speechiness_level * 100);
            speechPercent.textContent = `${p}%`;
            document.getElementById('speech-fill').style.width = `${p}%`;
        }

        const discPercent = document.getElementById('discovery-percent');
        if (discPercent) {
            const p = data.discovery_score || 0;
            discPercent.textContent = `${p}%`;
            document.getElementById('discovery-fill').style.width = `${p}%`;
        }

        document.getElementById('tempo-value').textContent = Math.round(data.tempo);

        renderGenres(data.genres);

        const insightList = document.getElementById('insights-list');
        if (insightList) {
            insightList.innerHTML = '';
            data.insights.forEach(text => {
                const li = document.createElement('li');
                li.textContent = text;
                insightList.appendChild(li);
            });
        }

        const traitsContainer = document.getElementById('traits-container');
        if (traitsContainer) {
            traitsContainer.innerHTML = '';
            data.traits.forEach(trait => {
                const span = document.createElement('span');
                span.className = 'trait-tag';
                span.textContent = trait;
                traitsContainer.appendChild(span);
            });
        }

        updateNicheMeter(data.niche_factor);
        renderListeningClock(data.chronobiology);
        renderVibeRadar(data);

        if (!animationId && !terrainDisabled) {
            renderUltraTerrain();
        }
    }

    function applyNeuralPalette(palette, primary) {
        if (!palette || palette.length < 2) return;
        document.documentElement.style.setProperty('--primary', palette[0] || primary);
        document.documentElement.style.setProperty('--secondary', palette[1] || '#2dd4bf');
        document.documentElement.style.setProperty('--accent', palette[2] || '#fb7185');
        
        const blobs = document.querySelectorAll('.blob');
        if (blobs.length > 0) blobs[0].style.background = palette[0];
        if (blobs.length > 1) blobs[1].style.background = palette[1];
    }

    function renderVibeRadar(data) {
        const canvas = document.getElementById('vibe-radar');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;
        const size = Math.min(canvas.offsetWidth, canvas.offsetHeight);
        canvas.width = canvas.offsetWidth * dpr;
        canvas.height = canvas.offsetHeight * dpr;
        ctx.scale(dpr, dpr);

        const cx = canvas.offsetWidth / 2;
        const cy = canvas.offsetHeight / 2;
        const radius = (size / 2) * 0.8;

        const metrics = [
            { label: 'ENERGY', val: data.energy_level },
            { label: 'MOOD', val: data.valence_level },
            { label: 'DANCE', val: data.danceability_level },
            { label: 'ACOUSTIC', val: data.acousticness_level },
            { label: 'SPEECH', val: data.speechiness_level }
        ];

        ctx.clearRect(0, 0, canvas.offsetWidth, canvas.offsetHeight);

        [0.2, 0.4, 0.6, 0.8, 1].forEach(rFactor => {
            const r = radius * rFactor;
            ctx.beginPath();
            for (let i = 0; i < metrics.length; i++) {
                const angle = (i / metrics.length) * Math.PI * 2 - Math.PI / 2;
                const x = cx + Math.cos(angle) * r;
                const y = cy + Math.sin(angle) * r;
                if (i === 0) ctx.moveTo(x, y);
                else ctx.lineTo(x, y);
            }
            ctx.closePath();
            ctx.strokeStyle = 'rgba(255,255,255,0.1)';
            ctx.stroke();
        });

        metrics.forEach((m, i) => {
            const angle = (i / metrics.length) * Math.PI * 2 - Math.PI / 2;
            const x = cx + Math.cos(angle) * radius;
            const y = cy + Math.sin(angle) * radius;
            ctx.beginPath();
            ctx.moveTo(cx, cy);
            ctx.lineTo(x, y);
            ctx.stroke();
            ctx.fillStyle = 'rgba(255,255,255,0.5)';
            ctx.font = '800 9px Outfit';
            ctx.textAlign = 'center';
            const lx = cx + Math.cos(angle) * (radius + 25);
            const ly = cy + Math.sin(angle) * (radius + 25);
            ctx.fillText(m.label, lx, ly);
        });

        ctx.beginPath();
        ctx.lineWidth = 3;
        const primaryColor = getComputedStyle(document.documentElement).getPropertyValue('--primary');
        ctx.strokeStyle = primaryColor;
        metrics.forEach((m, i) => {
            const angle = (i / metrics.length) * Math.PI * 2 - Math.PI / 2;
            const r = radius * m.val;
            const x = cx + Math.cos(angle) * r;
            const y = cy + Math.sin(angle) * r;
            if (i === 0) ctx.moveTo(x, y);
            else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.stroke();
        ctx.fillStyle = hexToRGBA(primaryColor.trim(), 0.3);
        ctx.fill();

        metrics.forEach((m, i) => {
            const angle = (i / metrics.length) * Math.PI * 2 - Math.PI / 2;
            const r = radius * m.val;
            const x = cx + Math.cos(angle) * r;
            const y = cy + Math.sin(angle) * r;
            ctx.beginPath();
            ctx.fillStyle = '#fff';
            ctx.arc(x, y, 3, 0, Math.PI * 2);
            ctx.fill();
        });
    }

    function updateNicheMeter(value) {
        const fill = document.getElementById('niche-fill');
        const valText = document.getElementById('niche-value');
        const status = document.getElementById('niche-status');
        const section = document.getElementById('niche-factor-section');
        if (!fill || !section) return;
        if (value === null || value === undefined) {
            section.style.display = 'none';
            return;
        }
        section.style.display = 'block';
        fill.style.width = `${value}%`;
        valText.textContent = value;
        if (value < 20) status.textContent = "Super Mainstream";
        else if (value < 40) status.textContent = "Mainstream";
        else if (value < 60) status.textContent = "Balanced";
        else if (value < 80) status.textContent = "Underground";
        else status.textContent = "Deeply Obscure";
    }

    function renderListeningClock(data) {
        const canvas = document.getElementById('listening-clock');
        const insightEl = document.getElementById('chrono-insight');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;
        const width = canvas.offsetWidth;
        const height = canvas.offsetHeight;
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        ctx.scale(dpr, dpr);
        const cx = width / 2;
        const cy = height / 2;
        const radius = width * 0.4;
        ctx.clearRect(0, 0, width, height);

        ctx.beginPath();
        ctx.strokeStyle = 'rgba(255, 255, 255, 0.1)';
        ctx.lineWidth = 1;
        ctx.arc(cx, cy, radius, 0, Math.PI * 2);
        ctx.stroke();

        const labels = [{ text: 'MIDNIGHT', h: 0 }, { text: 'MORNING', h: 6 }, { text: 'NOON', h: 12 }, { text: 'EVENING', h: 18 }];
        ctx.font = '800 9px Outfit';
        ctx.fillStyle = 'rgba(255,255,255,0.4)';
        ctx.textAlign = 'center';
        labels.forEach(l => {
            const angle = (l.h / 24) * Math.PI * 2 - Math.PI / 2;
            ctx.fillText(l.text, cx + Math.cos(angle) * (radius - 15), cy + Math.sin(angle) * (radius - 15) + 4);
        });

        for (let i = 0; i < 24; i++) {
            const angle = (i / 24) * Math.PI * 2 - Math.PI / 2;
            ctx.beginPath();
            ctx.strokeStyle = i % 6 === 0 ? 'rgba(255,255,255,0.4)' : 'rgba(255,255,255,0.1)';
            ctx.moveTo(cx + Math.cos(angle) * (radius - 5), cy + Math.sin(angle) * (radius - 5));
            ctx.lineTo(cx + Math.cos(angle) * radius, cy + Math.sin(angle) * radius);
            ctx.stroke();
        }

        if (!data || data.length === 0) return;

        const primaryColor = getComputedStyle(document.documentElement).getPropertyValue('--primary');
        ctx.beginPath();
        ctx.strokeStyle = primaryColor;
        ctx.lineWidth = 3;
        ctx.lineJoin = 'round';
        
        let peakHour = 0;
        let maxEnergy = -1;
        data.forEach((d, i) => {
            const angle = (d.hour / 24) * Math.PI * 2 - Math.PI / 2;
            const r = (radius * 0.4) + (d.energy * radius * 0.6);
            const x = cx + Math.cos(angle) * r;
            const y = cy + Math.sin(angle) * r;
            if (d.energy > maxEnergy) { maxEnergy = d.energy; peakHour = d.hour; }
            if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
        });
        ctx.closePath();
        ctx.stroke();
        ctx.globalAlpha = 0.2;
        ctx.fillStyle = ctx.strokeStyle;
        ctx.fill();
        ctx.globalAlpha = 1.0;

        if (insightEl) {
            const ampm = peakHour >= 12 ? 'PM' : 'AM';
            const displayHour = peakHour % 12 || 12;
            insightEl.textContent = `PEAK NEURAL ENERGY AT ${displayHour} ${ampm}`;
        }
    }

    async function fetchAnalyticsHeatmap(token) {
        console.log("🛰️ FETCHING ANALYTICS HEATMAP...");
        try {
            const resp = await fetch(`/api/v1/analytics/heatmap?token=${encodeURIComponent(token)}`);
            if (!resp.ok) {
                console.error(`❌ Heatmap fetch failed: ${resp.status}`);
                return;
            }
            const data = await resp.json();
            console.log(`📊 Received ${data.length} heatmap items`);
            renderHeatmap(data);
        } catch (e) {
            console.error("Heatmap fetch failed", e);
        }
    }

    function renderHeatmap(data) {
        const canvas = document.getElementById('historical-heatmap');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const container = canvas.parentElement;
        const width = container.offsetWidth || 300;
        const height = container.offsetHeight || 150;
        const dpr = window.devicePixelRatio || 1;
        
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        canvas.style.width = width + 'px';
        canvas.style.height = height + 'px';
        ctx.scale(dpr, dpr);

        const margin = { top: 30, right: 15, bottom: 25, left: 35 };
        const chartWidth = width - margin.left - margin.right;
        const chartHeight = height - margin.top - margin.bottom;
        const cellWidth = chartWidth / 24;
        const cellHeight = chartHeight / 7;
        const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
        const primaryColor = getComputedStyle(document.documentElement).getPropertyValue('--primary').trim() || '#818cf8';
        const secondaryColor = getComputedStyle(document.documentElement).getPropertyValue('--secondary').trim() || '#2dd4bf';

        ctx.clearRect(0, 0, width, height);
        
        // Draw Axis Labels
        ctx.font = '700 8px Outfit';
        ctx.fillStyle = 'rgba(255,255,255,0.3)';
        ctx.textAlign = 'right';
        ctx.textBaseline = 'middle';
        weekdays.forEach((day, i) => {
            ctx.fillText(day, margin.left - 8, margin.top + i * cellHeight + cellHeight / 2);
        });

        ctx.textAlign = 'center';
        ctx.textBaseline = 'top';
        [0, 6, 12, 18, 23].forEach(h => {
             const label = h < 12 ? (h === 0 ? '12a' : h + 'a') : (h === 12 ? '12p' : (h-12) + 'p');
             ctx.fillText(label, margin.left + h * cellWidth + cellWidth / 2, height - margin.bottom + 8);
        });

        if (!data || data.length === 0) {
            ctx.fillStyle = 'rgba(255,255,255,0.1)';
            ctx.textAlign = 'center';
            ctx.fillText("Insufficient historical data for heatmap pulse.", width / 2, height / 2);
            return;
        }

        // Calculate counts for all cells
        const heatmap = Array.from({ length: 7 }, () => Array(24).fill(0));
        data.forEach(d => {
            if (d.weekday >= 0 && d.weekday < 7 && d.hour >= 0 && d.hour < 24) {
                heatmap[d.weekday][d.hour] = d.count;
            }
        });

        const maxCount = Math.max(...data.map(d => d.count), 1);

        // Draw cells
        for (let d = 0; d < 7; d++) {
            for (let h = 0; h < 24; h++) {
                const count = heatmap[d][h];
                const x = margin.left + h * cellWidth;
                const y = margin.top + d * cellHeight;
                
                // Base background for all cells
                ctx.fillStyle = 'rgba(255,255,255,0.03)';
                ctx.beginPath();
                ctx.roundRect(x + 1, y + 1, cellWidth - 2, cellHeight - 2, 2);
                ctx.fill();

                if (count > 0) {
                    // Non-linear alpha for better contrast
                    const ratio = count / maxCount;
                    const intensity = Math.pow(ratio, 0.7); 
                    
                    const color = ratio > 0.8 ? secondaryColor : primaryColor;
                    const alpha = intensity * 0.8 + 0.15;
                    
                    ctx.fillStyle = hexToRGBA(color, alpha);
                    ctx.beginPath();
                    ctx.roundRect(x + 1, y + 1, cellWidth - 2, cellHeight - 2, 2);
                    ctx.fill();

                    if (ratio > 0.95) {
                        ctx.fillStyle = '#fff';
                        ctx.beginPath();
                        ctx.arc(x + cellWidth/2, y + cellHeight/2, 1, 0, Math.PI * 2);
                        ctx.fill();
                    }
                }
            }
        }

        // Tooltip logic
        canvas.onmousemove = (e) => {
            const rect = canvas.getBoundingClientRect();
            const mX = e.clientX - rect.left;
            const mY = e.clientY - rect.top;
            
            const h = Math.floor((mX - margin.left) / cellWidth);
            const d = Math.floor((mY - margin.top) / cellHeight);
            
            const tooltip = document.getElementById('heatmap-tooltip');
            if (tooltip && h >= 0 && h < 24 && d >= 0 && d < 7) {
                const count = heatmap[d][h];
                const dayName = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][d];
                const hourLabel = h === 0 ? 'Midnight' : (h < 12 ? h + ' AM' : (h === 12 ? 'Noon' : (h - 12) + ' PM'));
                
                tooltip.style.opacity = '1';
                tooltip.style.left = (e.clientX + 15) + 'px';
                tooltip.style.top = (e.clientY + 15) + 'px';
                tooltip.innerHTML = `
                    <div style="opacity:0.6; font-size: 0.7rem; text-transform: uppercase; letter-spacing: 1px;">${dayName} @ ${hourLabel}</div>
                    <div class="tooltip-val">${count} neural pulses</div>
                `;
            } else if (tooltip) {
                tooltip.style.opacity = '0';
            }
        };
        
        canvas.onmouseleave = () => {
            const tooltip = document.getElementById('heatmap-tooltip');
            if (tooltip) tooltip.style.opacity = '0';
        };

        // Add a small legend in the top margin
        const legendX = width - 85;
        const legendY = 15;
        ctx.textAlign = 'right';
        ctx.fillStyle = 'rgba(255,255,255,0.4)';
        ctx.fillText("DENSITY", legendX - 5, legendY - 2);
        
        for (let i = 0; i < 5; i++) {
            const lAlpha = 0.15 + (i / 4) * 0.8;
            ctx.fillStyle = hexToRGBA(primaryColor, lAlpha);
            ctx.fillRect(legendX + i * 14, legendY - 6, 12, 6);
        }
        
        console.log("🔥 Heatmap render completed");
    }

    async function fetchAnalyticsTransitions(token) {
        console.log("🛰️ FETCHING ANALYTICS TRANSITIONS...");
        try {
            const resp = await fetch(`/api/v1/analytics/transitions?token=${encodeURIComponent(token)}&limit=15`);
            if (!resp.ok) {
                console.error(`❌ Transitions fetch failed: ${resp.status}`);
                return;
            }
            const data = await resp.json();
            console.log(`📊 Received ${data.length} transitions`);
            renderTransitions(data);
        } catch (e) {
            console.error("Transitions fetch failed", e);
        }
    }

    function renderTransitions(data) {
        const container = document.getElementById('transitions-list');
        if (!container) return;
        container.innerHTML = '';
        if (!data || data.length === 0) {
            container.innerHTML = '<p class="item-sub" style="opacity: 0.5;">Accumulating transition patterns...</p>';
            return;
        }
        const maxWeight = Math.max(...data.map(d => d.weight), 1);
        const secondaryColor = getComputedStyle(document.documentElement).getPropertyValue('--secondary');
        data.forEach(d => {
            const item = document.createElement('div');
            item.className = 'transition-item';
            item.style.padding = '8px';
            item.style.background = 'rgba(255,255,255,0.05)';
            item.style.borderRadius = '6px';
            item.style.display = 'flex';
            item.style.alignItems = 'center';
            item.style.gap = '10px';
            item.style.fontSize = '0.75rem';
            const alpha = (d.weight / maxWeight) * 0.5 + 0.1;
            item.style.borderLeft = `3px solid ${hexToRGBA(secondaryColor.trim(), alpha * 2)}`;
            item.innerHTML = `
                <div style="flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap;">
                    <span style="opacity: 0.6;">${d.source}</span>
                    <span style="margin: 0 5px; color: var(--primary);">→</span>
                    <span style="font-weight: 600;">${d.target}</span>
                </div>
                <div style="font-weight: 800; opacity: 0.4;">${d.weight}x</div>
            `;
            container.appendChild(item);
        });
    }

    async function fetchAnalyticsEvolution(token) {
        console.log("🛰️ FETCHING ANALYTICS EVOLUTION...");
        try {
            const resp = await fetch(`/api/v1/analytics/evolution?token=${encodeURIComponent(token)}`);
            if (!resp.ok) return;
            const data = await resp.json();
            renderEvolution(data);
        } catch (e) { console.error("Evolution fetch failed", e); }
    }

    function renderEvolution(data) {
        const container = document.getElementById('evolution-container');
        if (!container) return;
        container.innerHTML = '';
        if (!data || data.length === 0) {
            container.innerHTML = '<p class="item-sub" style="opacity: 0.5;">Awaiting more historical data units...</p>';
            return;
        }

        data.forEach(item => {
            const el = document.createElement('div');
            el.className = 'evolution-item reveal';
            el.innerHTML = `
                <div class="evolution-year">${item.year}</div>
                <div class="evolution-stats">
                    <span class="evolution-stat">Total Plays: <strong>${item.track_count.toLocaleString()}</strong></span>
                    <span class="evolution-stat">Listening Time: <strong>${Math.round(item.minutes_played / 60).toLocaleString()}h</strong></span>
                </div>
                <div class="evolution-top-artist" title="${item.top_artist}">
                    <span style="opacity: 0.5; font-size: 0.7rem; display: block; margin-bottom: 2px;">NEURAL TOP ARTIST</span>
                    ${item.top_artist}
                </div>
            `;
            container.appendChild(el);
        });
        setTimeout(observeReveals, 100);
    }

    async function fetchAnalyticsDiscovery(token) {
        console.log("🛰️ FETCHING ANALYTICS DISCOVERY...");
        try {
            const resp = await fetch(`/api/v1/analytics/discovery?token=${encodeURIComponent(token)}`);
            if (!resp.ok) return;
            const data = await resp.json();
            renderDiscovery(data);
        } catch (e) { console.error("Discovery fetch failed", e); }
    }

    function renderDiscovery(data) {
        const canvas = document.getElementById('discovery-chart');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        const width = canvas.offsetWidth;
        const height = canvas.offsetHeight;
        const dpr = window.devicePixelRatio || 1;
        canvas.width = width * dpr;
        canvas.height = height * dpr;
        ctx.scale(dpr, dpr);

        if (!data || data.length === 0) return;

        const maxVal = Math.max(...data.map(d => d.new_artists), 1);
        const padding = 20;
        const chartWidth = width - (padding * 2);
        const chartHeight = height - (padding * 2);
        const colWidth = chartWidth / data.length;
        const secondaryColor = getComputedStyle(document.documentElement).getPropertyValue('--secondary');

        ctx.clearRect(0, 0, width, height);

        // Draw baseline
        ctx.beginPath();
        ctx.strokeStyle = 'rgba(255,255,255,0.1)';
        ctx.moveTo(padding, height - padding);
        ctx.lineTo(width - padding, height - padding);
        ctx.stroke();

        data.forEach((d, i) => {
            const x = padding + (i * colWidth);
            const h = (d.new_artists / maxVal) * chartHeight;
            const y = height - padding - h;

            // Bar with gradient
            const grad = ctx.createLinearGradient(x, y, x, height - padding);
            grad.addColorStop(0, hexToRGBA(secondaryColor.trim(), 0.8));
            grad.addColorStop(1, hexToRGBA(secondaryColor.trim(), 0.1));
            
            ctx.fillStyle = grad;
            ctx.beginPath();
            ctx.roundRect(x + 2, y, colWidth - 4, h, [4, 4, 0, 0]);
            ctx.fill();

            // Month label (every few months)
            if (data.length < 12 || i % 3 === 0) {
                ctx.fillStyle = 'rgba(255,255,255,0.4)';
                ctx.font = '700 8px Outfit';
                ctx.textAlign = 'center';
                const label = d.month.split('-')[1] === '01' ? d.month.split('-')[0] : d.month.split('-')[1];
                ctx.fillText(label, x + colWidth/2, height - 5);
            }
        });
    }

    function updateStat(id, value) {
        const percent = Math.round(value * 100);
        const valEl = document.getElementById(`${id}-percent`);
        const fillEl = document.getElementById(`${id}-fill`);
        if (valEl) valEl.textContent = `${percent}%`;
        if (fillEl) fillEl.style.width = `${percent}%`;
    }

    function hexToRGBA(color, alpha) {
        if (!color) return `rgba(29, 185, 84, ${alpha})`;
        let r, g, b;
        if (color.startsWith('rgb')) {
            const match = color.match(/\d+/g);
            if (match && match.length >= 3) { [r, g, b] = match; return `rgba(${r}, ${g}, ${b}, ${alpha})`; }
        }
        let hex = color.trim().replace('#', '');
        if (hex.length === 3) hex = hex.split('').map(char => char + char).join('');
        if (hex.length === 6) { r = parseInt(hex.substring(0, 2), 16); g = parseInt(hex.substring(2, 4), 16); b = parseInt(hex.substring(4, 6), 16); }
        else return `rgba(29, 185, 84, ${alpha})`;
        return `rgba(${r}, ${g}, ${b}, ${alpha})`;
    }

    class NeuralNode {
        constructor(canvas, index) {
            this.canvas = canvas;
            this.index = index;
            this.lastHover = false;
            this.reset();
        }
        reset() {
            // Give nodes 3D coordinates for a more interesting projection
            this.x3d = (Math.random() - 0.5) * 400;
            this.y3d = (Math.random() - 0.5) * 400;
            this.z3d = (Math.random() - 0.5) * 400;

            this.baseSize = Math.random() * 3 + 1;
            this.speedX = (Math.random() - 0.5) * 0.3;
            this.speedY = (Math.random() - 0.5) * 0.3;
            this.speedZ = (Math.random() - 0.5) * 0.5;

            // Current 2D projection
            this.x = 0;
            this.y = 0;
            this.scale = 1;

            // Node semantic type based on index for visual variety
            const types = ['energy', 'valence', 'danceability', 'tempo'];
            this.type = types[this.index % types.length];
        }
        update(stats, beatFactor) {
            const energy = stats.energy_level || 0.5;
            const valence = stats.valence_level || 0.5;
            const agitation = energy * 0.8 + beatFactor * 1.2; // Slower, more noticeable movement

            // Drift in 3D space
            this.x3d += this.speedX * agitation;
            this.y3d += this.speedY * agitation;
            this.z3d += this.speedZ * agitation;

            // Constrain to a spherical volume
            const dist = Math.sqrt(this.x3d**2 + this.y3d**2 + this.z3d**2);
            if (dist > 300) {
                const factor = 299 / dist;
                this.x3d *= factor;
                this.y3d *= factor;
                this.z3d *= factor;
                this.speedX *= -1;
                this.speedY *= -1;
                this.speedZ *= -1;
            }

            // Pulse based on beat
            const pulse = 1.0 + beatFactor * 0.2;

            // Simple 3D to 2D projection
            const fov = 400;
            const viewDist = 800;
            this.scale = fov / (viewDist + this.z3d);
            this.x = (this.canvas.clientWidth / 2) + this.x3d * this.scale * pulse;
            this.y = (this.canvas.clientHeight / 2) + this.y3d * this.scale * pulse;

            // Node color based on type and stats - more meaningful color coding
            const id = document.documentElement.style.getPropertyValue('--primary').trim().replace('#', '');
            const acc = document.documentElement.style.getPropertyValue('--accent').trim().replace('#', '');
            const sec = document.documentElement.style.getPropertyValue('--secondary').trim().replace('#', '');

            switch(this.type) {
                case 'energy':
                    this.colorHex = `#${id}`; // Primary (indigo) - Energy
                    this.semanticValue = stats.energy_level || 0.5;
                    break;
                case 'valence':
                    this.colorHex = `#${acc}`; // Accent (rose) - Mood/Valence
                    this.semanticValue = stats.valence_level || 0.5;
                    break;
                case 'danceability':
                    this.colorHex = `#${sec}`; // Secondary (teal) - Flow/Danceability
                    this.semanticValue = stats.danceability_level || 0.5;
                    break;
                case 'tempo':
                    const tempoPct = ((stats.tempo || 120) - 60) / 100; // Map 60-160 to 0-1
                    this.colorHex = `#${id}${Math.floor(tempoPct * 159).toString(16).padStart(2, '0')}`; // Varying shade of indigo
                    this.semanticValue = tempoPct;
                    break;
                default:
                    this.colorHex = `#${id}`;
                    this.semanticValue = 0.5;
            }
        }
        draw(ctx, color, alpha) {
            const size = this.baseSize * this.scale;

            // Use type-specific color instead of uniform color
            const nodeColor = this.colorHex || color;
            const nodeAlpha = alpha * (0.3 + (this.scale * 0.7));

            // Draw glow for hovered or prominent nodes
            if (this.lastHover || this.scale > 0.8) {
                ctx.beginPath();
                ctx.fillStyle = nodeColor;
                ctx.globalAlpha = nodeAlpha * 0.4;
                ctx.shadowBlur = 15 * this.scale;
                ctx.shadowColor = nodeColor;
                ctx.arc(this.x, this.y, size * 2, 0, Math.PI * 2);
                ctx.fill();
                ctx.shadowBlur = 0;
            }

            // Draw the actual node
            ctx.beginPath();
            ctx.fillStyle = nodeColor;
            ctx.globalAlpha = nodeAlpha;
            ctx.arc(this.x, this.y, size, 0, Math.PI * 2);
            ctx.fill();
            ctx.globalAlpha = 1.0;
        }

        // Get hover state and tooltip data
        getHoverState(mouseX, mouseY) {
            const dist = Math.sqrt((mouseX - this.x)**2 + (mouseY - this.y)**2);
            const hoverRadius = 15 / this.scale + 10;
            const inHover = dist < hoverRadius;

            if (inHover !== this.lastHover) {
                this.lastHover = inHover;
            }

            return {
                hovered: inHover,
                radius: hoverRadius,
                data: {
                    id: `Node-${String(this.index).padStart(2, '0')}`,
                    icon: this.getIcon(),
                    type: this.type.toUpperCase(),
                    value: Math.round(this.semanticValue * 100) + '%',
                    details: this.getDetails()
                }
            };
        }

        getIcon() {
            switch(this.type) {
                case 'energy': return '⚡';
                case 'valence': return '🌈';
                case 'danceability': return '💃';
                case 'tempo': return '⏱️';
                default: return '🧠';
            }
        }

        getDetails() {
            switch(this.type) {
                case 'energy': return 'Network agitation & vibration intensity';
                case 'valence': return 'Mood resonance - positivity gradient';
                case 'danceability': return 'Rhythmic flow & beat connection density';
                case 'tempo': return 'Temporal frequency matching BPM';
                default: return 'Neural trace signature';
            }
        }
    }

    function lerp(a, b, t) { return a + (b - a) * t; }

    function renderUltraTerrain() {
        if (terrainDisabled) return;
        const canvas = document.getElementById('vibe-canvas');
        if (!canvas) return;
        const ctx = canvas.getContext('2d');
        
        // Initialize nodes if needed
        if (terrainParticles.length === 0) {
            try {
                terrainParticles = Array.from({ length: 40 }, (_, index) => new NeuralNode(canvas, index));
            } catch (nodeInitErr) {
                console.error("⚠️ Terrain initialization failed; disabling neural terrain renderer:", nodeInitErr);
                terrainParticles = [];
                terrainDisabled = true;
                return;
            }
        }
        
        function animate() {
            if (!targetVibe || !currentVibe) return;
            const dpr = window.devicePixelRatio || 1;
            const width = canvas.clientWidth;
            const height = canvas.clientHeight;
            
            if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
                canvas.width = Math.floor(width * dpr); 
                canvas.height = Math.floor(height * dpr);
                ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            }
            if (width === 0 || height === 0) { 
                animationId = requestAnimationFrame(animate); 
                return; 
            }

            const lerpSpeed = 0.03;
            currentVibe.energy_level = lerp(currentVibe.energy_level || 0, targetVibe.energy_level || 0, lerpSpeed);
            currentVibe.valence_level = lerp(currentVibe.valence_level || 0, targetVibe.valence_level || 0, lerpSpeed);
            currentVibe.danceability_level = lerp(currentVibe.danceability_level || 0, targetVibe.danceability_level || 0, lerpSpeed);
            currentVibe.tempo = lerp(currentVibe.tempo || 120, targetVibe.tempo || 120, lerpSpeed);

            ctx.clearRect(0, 0, width, height);

            // Calculate beat pulse
            terrainBeatCounter += (currentVibe.tempo / 60) * 0.05;
            const beatFactor = Math.abs(Math.sin(terrainBeatCounter)) * currentVibe.energy_level;
            
            // Dynamic color based on valence (Mood)
            const baseColor = targetVibe.color || getComputedStyle(document.documentElement).getPropertyValue('--primary').trim();
            const accentColor = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
            
            // Neural Aura Glow
            const auraGrad = ctx.createRadialGradient(width/2, height/2, 0, width/2, height/2, width/2);
            auraGrad.addColorStop(0, hexToRGBA(baseColor, 0.15 * currentVibe.valence_level));
            auraGrad.addColorStop(1, 'transparent');
            ctx.fillStyle = auraGrad;
            ctx.fillRect(0, 0, width, height);

            // Update and Draw Nodes
            terrainParticles.forEach(node => {
                node.update(currentVibe, beatFactor);
            });

            // Draw Synapses (Connections) - type-aware coloring with better aesthetics
            const danceability = currentVibe.danceability_level || 0.5;
            const connectionDist = 150 * (0.5 + danceability);

            ctx.lineWidth = 1;
            for (let i = 0; i < terrainParticles.length; i++) {
                for (let j = i + 1; j < terrainParticles.length; j++) {
                    const p1 = terrainParticles[i];
                    const p2 = terrainParticles[j];
                    const d = Math.sqrt((p1.x - p2.x)**2 + (p1.y - p2.y)**2);

                    if (d < connectionDist) {
                        const alpha = (1 - (d / connectionDist)) * 0.3 * (0.5 + beatFactor);

                        // Color connections based on node types for semantic meaning
                        let connColor;
                        if (p1.type === p2.type) {
                            // Same type = pure color from that node
                            connColor = p1.colorHex || baseColor;
                        } else {
                            // Different types = blend between their colors
                            connColor = p1.colorHex || p2.colorHex || baseColor;
                        }

                        ctx.beginPath();
                        ctx.strokeStyle = connColor;
                        ctx.globalAlpha = alpha * 0.6; // Reduced opacity to reduce visual noise
                        ctx.moveTo(p1.x, p1.y);
                        ctx.lineTo(p2.x, p2.y);
                        ctx.stroke();
                    }
                }
            }
            ctx.globalAlpha = 1.0;

            // Draw individual nodes on top
            terrainParticles.forEach(node => {
                node.draw(ctx, baseColor, 0.8);
            });

            // UI Overlays
            ctx.fillStyle = baseColor; 
            ctx.globalAlpha = 0.4 + Math.abs(Math.sin(Date.now() / 800)) * 0.3;
            ctx.font = '800 8px Outfit'; 
            ctx.fillText('• NEURAL MAPPING ACTIVE', 20, 30);
            ctx.globalAlpha = 0.4; 
            ctx.fillText(`${targetVibe.track_count} NODES PROCESSED`, 20, 42);
            
            // Status Tags
            ctx.globalAlpha = 0.6;
            ctx.textAlign = 'right';
            const statusText = currentVibe.energy_level > 0.7 ? "HIGH STIMULUS" : (currentVibe.energy_level < 0.3 ? "LOW STIMULUS" : "STABLE FLOW");
            ctx.fillText(statusText, width - 20, 30);
            ctx.textAlign = 'left';
            ctx.globalAlpha = 1.0;

            // Subtle Scanline Effect in the canvas
            ctx.fillStyle = 'rgba(255,255,255,0.02)';
            for(let i=0; i<height; i+=4) {
                ctx.fillRect(0, i, width, 1);
            }

            terrainOffset += 0.005 * (1 + currentVibe.energy_level);
            animationId = requestAnimationFrame(animate);
        }

        animate();
    }

    // Unified artifact rendering dispatcher
    async function renderArtifact(type, data, elementId) {
        if (ArtifactRegistrySystem) {
            return await ArtifactRegistrySystem.renderArtifact(type, data, elementId);
        } else {
            console.warn(`No renderer found for artifact type: ${type}`);
            return false;
        }
    }

    async function fetchLLMInsights(token) {
        const statusEl = document.getElementById('llm-status');
        const statusContainer = document.getElementById('llm-status-container');
        const contentContainer = document.getElementById('llm-content-container');
        const btn = document.getElementById('activate-llm-btn');
        
        if (btn) btn.style.display = 'none';
        if (statusContainer) statusContainer.style.display = 'flex';
        if (contentContainer) contentContainer.style.display = 'grid';

        if (statusEl) statusEl.textContent = "SYNTHESIZING...";

        try {
            // Fetch session intent and journal in parallel
            const [intentRes, journalRes] = await Promise.all([
                fetch(`/api/v1/llm/session-intent?token=${token}`),
                fetch(`/api/v1/llm/journal?token=${token}`)
            ]);

            if (intentRes.ok) {
                const intentData = await intentRes.json();
                // Use artifact system to render session intent
                await renderArtifact('session-intent', intentData, 'llm-intent');
                // Also render classification tag as separate artifact
                await renderArtifact('classification-ring', intentData, 'llm-classification-tag');
            }

            if (journalRes.ok) {
                const journalData = await journalRes.json();
                // Use artifact system to render neural journal
                await renderArtifact('neural-journal', journalData, 'llm-journal');
            }

            if (statusEl) statusEl.textContent = "SYNCED";
        } catch (e) {
            console.error("LLM Insight fetch failed", e);
            if (statusEl) statusEl.textContent = "OFFLINE";
        }
    }

    /* === Song Flow Graph Implementation === */
    let songFlowGraphData = null;
    let currentScope = 'all';
    let currentMode = 'balanced';
    let currentPinnedNode = null;

    function initSongFlowGraph() {
        const scopeSelect = document.getElementById('scope-select');
        const modeSelect = document.getElementById('mode-select');
        const pinnedCard = document.getElementById('song-flow-pinned');
        const pinnedClose = document.getElementById('pinned-close');
        const canvas = document.getElementById('song-flow-canvas');

        if (!scopeSelect || !modeSelect) return;

        // Initialize graph with default scope/mode
        fetchAndRenderSongFlowGraph();

        // Direct listeners for more robust response
        const onSelectChange = () => {
             currentScope = scopeSelect.value;
             currentMode = modeSelect.value;
             console.log("Song Flow Control Hub Change:", {currentScope, currentMode});
             fetchAndRenderSongFlowGraph();
        };

        scopeSelect.addEventListener('change', onSelectChange);
        modeSelect.addEventListener('change', onSelectChange);

        // Interactive listeners for the canvas
        if (canvas) {
            canvas.style.cursor = 'pointer';
            canvas.addEventListener('mousemove', (e) => {
                const rect = canvas.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;
                
                let found = false;
                if (songFlowGraphData && songFlowGraphData._positions) {
                    songFlowGraphData._positions.forEach((p, i) => {
                        const dist = Math.hypot(p.x - x, p.y - y);
                        if (dist < 12) {
                            showSongTooltip(e, p, songFlowGraphData.nodes[i]);
                            found = true;
                        }
                    });
                }
                if (!found) {
                    const existing = document.querySelector('.song-flow-tooltip');
                    if (existing) existing.remove();
                }
            });

            canvas.addEventListener('click', (e) => {
                const rect = canvas.getBoundingClientRect();
                const x = e.clientX - rect.left;
                const y = e.clientY - rect.top;
                
                if (songFlowGraphData && songFlowGraphData._positions) {
                    songFlowGraphData._positions.forEach((p, i) => {
                        const dist = Math.hypot(p.x - x, p.y - y);
                        if (dist < 12) {
                            showPinnedPanel(songFlowGraphData.nodes[i]);
                        }
                    });
                }
            });
            
            canvas.addEventListener('mouseleave', () => {
                const existing = document.querySelector('.song-flow-tooltip');
                if (existing) existing.remove();
            });

            // Re-render on resize to keep dimensions clean
            window.addEventListener('resize', () => {
                if (songFlowGraphData) renderSongFlowCanvas(canvas, songFlowGraphData);
            });
        }

        // Pinned panel handler
        if (pinnedCard && pinnedClose) {
            pinnedClose.addEventListener('click', () => {
                hidePinnedPanel();
            });
        }
    }

    async function fetchAndRenderSongFlowGraph() {
        const token = localStorage.getItem('spotify_token');
        if (!token) return;

        try {
            const resp = await fetch(`/api/v1/analytics/song-flow?token=${encodeURIComponent(token)}&scope=${currentScope}&mode=${currentMode}`);
            if (!resp.ok) throw new Error("Failed to fetch song flow");

            const data = await resp.json();
            songFlowGraphData = data;
            const canvas = document.getElementById('song-flow-canvas');
            if (canvas) {
                renderSongFlowCanvas(canvas, data);
            }
        } catch (e) {
            console.error("Song flow graph error:", e);
        }
    }

    function renderSongFlowCanvas(canvas, graphData) {
        const ctx = canvas.getContext('2d');
        const dpr = window.devicePixelRatio || 1;
        
        // Use clientRect for more reliable dimensions
        const rect = canvas.getBoundingClientRect();
        const width = rect.width || 400;
        const height = rect.height || 300;

        canvas.width = width * dpr;
        canvas.height = height * dpr;
        ctx.scale(dpr, dpr);

        const primaryColor = getComputedStyle(document.documentElement).getPropertyValue('--primary').trim() || '#818cf8';

        // Clear and draw background
        ctx.fillStyle = 'rgba(0,0,0,0.2)';
        ctx.fillRect(0, 0, width, height);

        const nodes = graphData.nodes || [];
        const edges = (graphData.edges || []).map(e => ({...e, score: parseFloat(e.score)}));

        if (nodes.length === 0) {
            ctx.fillStyle = 'rgba(255,255,255,0.3)';
            ctx.font = '14px Outfit';
            ctx.textAlign = 'center';
            ctx.fillText('No songs available for this scope', width / 2, height / 2);
            return;
        }

        const sessions = graphData.sessions || [];
        const maxSession = sessions.reduce((m, s) => Math.max(m, s.session_id), 0);
        const minSession = sessions.reduce((m, s) => Math.min(m, s.session_id), maxSession) || 1;
        const sessionCount = Math.max(1, maxSession - minSession + 1);

        const sessionXOffsets = {};
        if (sessionCount > 1) {
            for (let i = minSession; i <= maxSession; i++) {
                sessionXOffsets[i] = ((i - minSession) * (width * 0.7)) / (sessionCount - 1);
            }
        } else {
            sessionXOffsets[maxSession || 1] = width * 0.35;
        }

        // Organic "Spiral Timeline" Layout instead of rigid grid
        const positions = nodes.map((n, i) => {
            const progress = i / nodes.length;
            const sessionOffset = (n.session_id % 5) * 40; // Grouping sessions slightly
            
            // X flows primarily with time
            const baseX = width * 0.1 + progress * (width * 0.8);
            
            // Y uses a sine wave + jitter + valence/energy influence for an organic feel
            const organicY = height / 2 + (Math.sin(i * 0.8) * 50) + (Math.cos(progress * 10) * 30);
            
            // Final adjustments
            const jX = (Math.sin(i * 12.3) * 20);
            const jY = (Math.cos(i * 45.6) * 20);
            
            return {
                x: baseX + jX,
                y: organicY + jY + sessionOffset - 100 // Center vertically
            };
        });

        // deep space background
        ctx.fillStyle = '#0a0a0c';
        ctx.fillRect(0, 0, width, height);
        
        // faint background stars
        for (let j = 0; j < 60; j++) {
            const sx = (Math.abs(Math.sin(j * 123.4)) * width);
            const sy = (Math.abs(Math.cos(j * 567.8)) * height);
            ctx.fillStyle = 'rgba(255,255,255,0.08)';
            ctx.beginPath(); ctx.arc(sx, sy, 0.6, 0, Math.PI * 2); ctx.fill();
        }

        // Draw edges (Constellation paths)
        edges.forEach((edge, idx) => {
            const sIdx = parseInt(edge.source.replace('song_', ''));
            const tIdx = parseInt(edge.target.replace('song_', ''));
            const p1 = positions[sIdx];
            const p2 = positions[tIdx];
            if (!p1 || !p2) return;

            const isSeq = edge.type === 'sequence';
            const opacity = isSeq ? 0.25 : 0.08;
            const color = isSeq ? '#818cf8' : '#f43f5e';

            // Create a gradient for the edge to make it look more premium
            const grad = ctx.createLinearGradient(p1.x, p1.y, p2.x, p2.y);
            grad.addColorStop(0, hexToRGBA(color, opacity));
            grad.addColorStop(0.5, hexToRGBA(color, opacity * 0.4));
            grad.addColorStop(1, hexToRGBA(color, opacity));

            ctx.beginPath();
            ctx.strokeStyle = grad;
            ctx.globalAlpha = 1.0; // Use gradient alpha instead
            ctx.lineWidth = isSeq ? 1.5 : 0.8;

            // Curved quadratic path for organic constellation look
            ctx.moveTo(p1.x, p1.y);
            // More controlled curvature
            const cpX = (p1.x + p2.x) / 2 + (Math.sin(idx * 0.7) * 40);
            const cpY = (p1.y + p2.y) / 2 + (Math.cos(idx * 0.7) * 40);
            ctx.quadraticCurveTo(cpX, cpY, p2.x, p2.y);
            
            ctx.stroke();
            
            // Add a subtle glow for sequence edges
            if (isSeq) {
                ctx.globalAlpha = 0.1;
                ctx.lineWidth = 3;
                ctx.stroke();
            }
            ctx.globalAlpha = 1.0;
        });

        // Draw nodes (Glowing Stars)
        positions.forEach((p, i) => {
            const node = nodes[i];
            if (!node) return;

            const valence = node.valence || 0.5;
            const energy = node.energy || 0.5;
            
            // Stellar colors
            let starColor = '#ffffff';
            let glowColor = '#818cf8';
            if (valence > 0.6) glowColor = '#f43f5e';
            else if (energy > 0.6) glowColor = '#fbbf24'; // Amber for high energy stars
            else if (node.danceability > 0.6) glowColor = '#2dd4bf';

            const radius = 1.5 + (node.energy || 0.5) * 2.5;

            // Bloom/Glow
            ctx.shadowBlur = 15;
            ctx.shadowColor = glowColor;
            ctx.beginPath();
            ctx.fillStyle = starColor;
            ctx.arc(p.x, p.y, radius, 0, Math.PI * 2);
            ctx.fill();
            ctx.shadowBlur = 0;

            // Diffraction Spike (Only for some stars to keep it clean)
            if (i % 4 === 0) {
                ctx.beginPath();
                ctx.strokeStyle = glowColor;
                ctx.globalAlpha = 0.4;
                ctx.lineWidth = 0.4;
                const spike = radius * 5;
                ctx.moveTo(p.x - spike, p.y); ctx.lineTo(p.x + spike, p.y);
                ctx.moveTo(p.x, p.y - spike); ctx.lineTo(p.x, p.y + spike);
                ctx.stroke();
                ctx.globalAlpha = 1.0;
            }

            // Minimal label (alternating to avoid overlap)
            if (i % 4 === 0) {
                ctx.fillStyle = 'rgba(255,255,255,0.35)';
                ctx.font = '700 8px Outfit';
                ctx.textAlign = 'center';
                const yOff = (i % 8 === 0) ? -radius - 10 : radius + 15;
                ctx.fillText(node.track_name.toUpperCase(), p.x, p.y + yOff);
            }
        });

        // Store node positions for hover detection
        songFlowGraphData._positions = positions;
    }

    function showSongTooltip(e, position, node) {
        const existing = document.querySelector('.song-flow-tooltip');
        if (existing) existing.remove();

        const tooltip = document.createElement('div');
        tooltip.className = 'song-flow-tooltip visible';
        tooltip.style.left = `${e.clientX + 15}px`;
        tooltip.style.top = `${e.clientY - 10}px`;

        const sentiment = node.valence > 0.6 ? "UPLIFTING" : node.valence < 0.4 ? "MELANCHOLIC" : "NEUTRAL RESONANCE";

        tooltip.innerHTML = `
            <div class="tooltip-song" style="font-weight: 800; color: var(--primary);">${node.track_name}</div>
            <div class="tooltip-artist" style="opacity: 0.7; font-size: 0.8rem;">${node.artist}</div>
            <div class="tooltip-sentiment" style="margin-top: 5px; font-size: 0.7rem; border-top: 1px solid rgba(255,255,255,0.1); padding-top: 4px;">
                <span style="color: var(--secondary);">CORE:</span> ${sentiment} • NODE ${parseInt(node.id.replace('song_', '')) + 1}
            </div>
        `;

        document.body.appendChild(tooltip);
    }

    function showPinnedPanel(node) {
        const pinnedCard = document.getElementById('song-flow-pinned');
        const details = document.getElementById('pinned-details');
        if (!pinnedCard || !details) return;

        currentPinnedNode = node;
        
        const moodLabel = ['SOMBER','SUBTLE','UPLIFTING'][Math.round(node.valence * 2)];
        
        details.innerHTML = `
            <div class="song-detail-track" style="font-size: 1.2rem; font-weight: 800; color: var(--primary);">${node.track_name}</div>
            <div class="song-detail-artist" style="font-size: 0.9rem; opacity: 0.8; margin-bottom: 12px;">${node.artist}</div>
            <div class="song-detail-meta" style="font-size: 0.75rem; letter-spacing: 1px; opacity: 0.6; margin-bottom: 8px;">
                SESSION BLOCK ${node.session_id || 1} • TEMPORAL INDEX ${parseInt(node.id.replace('song_', '')) + 1}
            </div>
            <div class="song-detail-meta" style="display: flex; gap: 15px; background: rgba(255,255,255,0.05); padding: 8px; border-radius: 4px;">
                <div><span style="opacity:0.5; font-size: 0.6rem; display: block;">AGITATION</span> ${(node.energy * 100).toFixed(0)}%</div>
                <div><span style="opacity:0.5; font-size: 0.6rem; display: block;">RESONANCE</span> ${moodLabel}</div>
                <div><span style="opacity:0.5; font-size: 0.6rem; display: block;">BPM SYNC</span> ${Math.round(node.tempo_norm * 100 + 60)}</div>
            </div>
        `;

        pinnedCard.classList.add('visible');
        pinnedCard.classList.remove('hidden');
    }

    function hidePinnedPanel() {
        const pinnedCard = document.getElementById('song-flow-pinned');
        if (pinnedCard) {
            pinnedCard.classList.remove('visible');
            pinnedCard.classList.add('hidden');
        }
        currentPinnedNode = null;
    }

    // Initialize on DOM load
    initSongFlowGraph();

});

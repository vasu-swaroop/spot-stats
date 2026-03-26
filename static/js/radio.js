/* SpotStats Radio — radio.js
 * Client-side logic for the feedback-driven interactive radio.
 * Controls Spotify via the backend API (queue injection / playlist sync).
 * NO in-browser audio playback — all listening happens in the Spotify app.
 */

const API = {
  start:        (token, body)   => fetch(`/api/v1/radio/start?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(body) }),
  takeOver:     (token)         => fetch(`/api/v1/radio/take-over-player?token=${token}`, { method: 'POST' }),
  queue:        (sid, token, r) => fetch(`/api/v1/radio/${sid}/queue?token=${token}&remaining=${r}`),
  feedback:     (sid, token, b) => fetch(`/api/v1/radio/${sid}/feedback?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(b) }),
  addToQueue:   (sid, token, b) => fetch(`/api/v1/radio/${sid}/add-to-queue?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(b) }),
  queueAll:     (sid, token, ids) => fetch(`/api/v1/radio/${sid}/queue-all?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(ids) }),
  syncPlaylist: (sid, token, ids) => fetch(`/api/v1/radio/${sid}/sync-playlist?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(ids) }),
  state:        (sid, token)    => fetch(`/api/v1/radio/${sid}/state?token=${token}`),
  end:          (sid)           => fetch(`/api/v1/radio/${sid}`, { method: 'DELETE' }),
  search:       (token, q)      => fetch(`/api/v1/radio/search-seed?token=${token}&query=${encodeURIComponent(q)}`),
  getSpotifyQueue: (token)      => fetch(`/api/v1/radio/spotify-queue?token=${token}`),
};

// ─── State ───────────────────────────────────────────────────────────────────

let sessionId    = null;
let queue        = [];   // RadioTrack[]
let currentTrack = null; // the "now playing" display track
let fallbackMode = false;
let token        = null;
let syncedTracks = [];   // track IDs currently in the managed playlist
let radioMode    = 'explore'; // 'explore' | 'autopilot'
let autoSync     = false; // automatically sync current queue to a managed Spotify playlist
let liveOverride = false; // dynamically replace entire upcoming queue
let queuedToSpotify = new Set(); // track IDs already added to Spotify queue (per session)
let lastQueueIds = new Set(); // To track which items are new in the current render
let spotifyQueueExpanded = false; // to save API rate limiting, only fetch when open
let isFetchingSpotifyQueue = false; // Prevent overlapping requests
let lastFetchTimestamp = 0; // For throttling

// ─── Init ─────────────────────────────────────────────────────────────────────

document.addEventListener('DOMContentLoaded', () => {
  token = new URLSearchParams(window.location.search).get('token')
       || localStorage.getItem('spotify_token');
  if (!token) {
    showError('No Spotify token found. <a href="/api/v1/login?redirect=true">Login here</a>.');
    return;
  }

  bindUI();
  openSeedModal();
  loadSearchSuggestions('');
  setMode('explore');
  updateAutoSyncToggle();
  updateLiveOverrideToggle();

  // Fetch Spotify queue periodically (only if expanded and tab is visible)
  setInterval(() => {
    if (spotifyQueueExpanded && document.visibilityState === 'visible' && sessionId) {
       fetchSpotifyQueue();
    }
  }, 20000); 
});

// ─── UI binding ──────────────────────────────────────────────────────────────

function bindUI() {
  // Seed modal search
  document.getElementById('seed-search-input').addEventListener('input', e => {
    debounce(() => loadSearchSuggestions(e.target.value), 300)();
  });
  document.getElementById('seed-search-input').addEventListener('keydown', e => {
    if (e.key === 'Enter') loadSearchSuggestions(e.target.value);
  });

  // Now Playing Feedback
  document.querySelectorAll('.np-fb-btn').forEach(btn => {
    btn.addEventListener('click', () => sendFeedback(btn.dataset.type, currentTrack, btn));
  });

  // Mode toggles
  document.getElementById('btn-mode-explore').addEventListener('click', () => setMode('explore'));
  document.getElementById('btn-mode-autopilot').addEventListener('click', () => setMode('autopilot'));

  // Auto-sync toggle
  document.getElementById('btn-auto-sync-toggle').addEventListener('click', () => {
    autoSync = !autoSync;
    updateAutoSyncToggle();
    showToast(autoSync ? '🔄 Auto-sync ON' : '🔄 Auto-sync OFF');
    if (autoSync && queue.length > 0) syncPlaylist();
  });

  // Live Override toggle
  document.getElementById('btn-live-override-toggle').addEventListener('click', () => {
    liveOverride = !liveOverride;
    updateLiveOverrideToggle();
    showToast(liveOverride ? '🚀 Live Override ON' : '🚀 Live Override OFF');
  });

  // Control buttons
  document.getElementById('btn-queue-all').addEventListener('click', queueAllToSpotify);
  document.getElementById('btn-sync-playlist').addEventListener('click', syncPlaylist);
  
  // Spotify queue refresh
  document.getElementById('refresh-spotify-queue')?.addEventListener('click', fetchSpotifyQueue);
}

function setMode(mode) {
  radioMode = mode;
  const btnExplore = document.getElementById('btn-mode-explore');
  const btnAutopilot = document.getElementById('btn-mode-autopilot');
  const statusEl = document.getElementById('mode-status');
  const statusText = document.getElementById('mode-status-text');

  if (mode === 'explore') {
    btnExplore.classList.add('active');
    btnAutopilot.classList.remove('active');
    statusEl.classList.remove('autopilot');
    statusText.textContent = 'Feedback refreshes suggestions only. Queue tracks manually with ⊕ Queue.';
    showToast('🔍 Switched to Explore mode');
  } else {
    btnAutopilot.classList.add('active');
    btnExplore.classList.remove('active');
    statusEl.classList.add('autopilot');
    statusText.textContent = 'Autopilot is active. Shaping the radio will automatically push tracks to Spotify.';
    showToast('🚀 Switched to Autopilot mode');

    // Automatically push what we have when entering autopilot
    // (but only if we're not currently in Live Override, which manages the whole context)
    if (queue.length > 0 && !liveOverride) {
      console.log('[Autopilot] Initializing Autopilot queue...');
      API.state(sessionId, token).then(r => {
         if (!r.ok) throw new Error('State fetch failed');
         return r.json();
      }).then(data => {
         handleNewToken(data);
         const qSize = (data.spotify_queue_size !== undefined) ? data.spotify_queue_size : 99;
         if (qSize <= 0) {
            console.log(`[Autopilot] Spotify queue is empty (${qSize}). Pushing initial tracks.`);
            autoQueueNewTracks(queue.slice(0, 3));
         } else {
            console.log(`[Autopilot] Spotify queue has ${qSize} tracks. Skipping initial push.`);
         }
      }).catch(err => {
         console.warn('[Autopilot] State check failed, falling back to push.', err);
         autoQueueNewTracks(queue.slice(0, 3));
      });
    }
  }
}

function toggleAdvanced() {
  const panel = document.getElementById('advanced-panel');
  const icon = document.getElementById('advanced-toggle-icon');
  if (panel.classList.contains('open')) {
    panel.classList.remove('open');
    icon.textContent = '▸';
  } else {
    panel.classList.add('open');
    icon.textContent = '▾';
  }
}

function toggleSpotifyQueue() {
  spotifyQueueExpanded = !spotifyQueueExpanded;
  const content = document.getElementById('spotify-queue-content');
  const icon = document.getElementById('spotify-queue-toggle-icon');
  const syncBtn = document.getElementById('refresh-spotify-queue');
  
  if (spotifyQueueExpanded) {
    content.style.display = 'block';
    icon.style.transform = 'rotate(90deg)';
    syncBtn.style.opacity = '1';
    syncBtn.style.pointerEvents = 'auto';
    fetchSpotifyQueue(); // Immediate fetch on expand
  } else {
    content.style.display = 'none';
    icon.style.transform = 'rotate(0deg)';
    syncBtn.style.opacity = '0';
    syncBtn.style.pointerEvents = 'none';
  }
}
window.toggleSpotifyQueue = toggleSpotifyQueue;

function updateAutoSyncToggle() {
  const btn = document.getElementById('btn-auto-sync-toggle');
  if (!btn) return;
  btn.textContent = autoSync ? '🔄 Auto-Sync: ON' : '🔄 Auto-Sync: OFF';
  btn.style.background = autoSync ? 'rgba(124,58,237,0.15)' : 'transparent';
  btn.style.borderColor = autoSync ? 'rgba(124,58,237,0.4)' : '';
  btn.style.color = autoSync ? 'var(--accent2)' : '';
}

function updateLiveOverrideToggle() {
  const btn = document.getElementById('btn-live-override-toggle');
  if (!btn) return;
  btn.textContent = liveOverride ? '🚀 Live Override: ON' : '🚀 Live Override: OFF';
  btn.style.background = liveOverride ? 'rgba(239,68,68,0.12)' : 'transparent';
  btn.style.borderColor = liveOverride ? 'rgba(239,68,68,0.4)' : '';
  btn.style.color = liveOverride ? '#f87171' : '';
}

// ─── Seed Modal ───────────────────────────────────────────────────────────────

function openSeedModal() {
  document.getElementById('seed-modal').classList.add('active');
}

function closeSeedModal() {
  document.getElementById('seed-modal').classList.remove('active');
}

async function loadSearchSuggestions(query) {
  if (!token) return;
  try {
    const resp = await API.search(token, query);
    const data = await resp.json();
    renderSeedResults(data);
  } catch (e) {
    console.error('Search error', e);
  }
}

function renderSeedResults(data) {
  const container = document.getElementById('seed-results');
  container.innerHTML = '';

  const tracks = data.tracks || [];
  const artists = data.artists || [];

  if (tracks.length === 0 && artists.length === 0) {
    container.innerHTML = '<p class="no-results">No results found in cache.</p>';
    return;
  }

  if (tracks.length) {
    const header = document.createElement('div');
    header.className = 'result-group-header';
    header.textContent = '🎵 Tracks';
    container.appendChild(header);
    tracks.forEach(t => container.appendChild(makeSeedCard(t, 'track')));
  }

  if (artists.length) {
    const header = document.createElement('div');
    header.className = 'result-group-header';
    header.textContent = '🎤 Artists';
    container.appendChild(header);
    artists.forEach(a => container.appendChild(makeSeedCard(a, 'artist')));
  }
}

function makeSeedCard(item, type) {
  const card = document.createElement('div');
  card.className = 'seed-card';
  card.innerHTML = `
    <img src="${item.image_url || '/static/css/placeholder.png'}" alt="" onerror="this.src='data:image/svg+xml,<svg/>'">
    <div class="seed-info">
      <span class="seed-name">${item.name}</span>
      <span class="seed-sub">${type === 'track' ? item.artist : (item.genres || []).slice(0,2).join(', ') || 'Artist'}</span>
    </div>
    <button class="seed-pick-btn">${type === 'track' ? 'Seed Track' : 'Seed Artist'}</button>
  `;
  card.querySelector('.seed-pick-btn').addEventListener('click', () => {
    startSession(type === 'track' ? item.id : null, type === 'artist' ? item.id : null, item.artist_id || null);
  });
  return card;
}

function handleNewToken(data) {
  if (data && data.new_token) {
    console.log('[Radio] Token refreshed from backend response');
    token = data.new_token;
    localStorage.setItem('spotify_token', token);
  }
}

async function startSession(seedTrackId, seedArtistId) {
  closeSeedModal();
  showLoading(true);

  try {
    const resp = await API.start(token, {
      seed_track_id: seedTrackId || null,
      seed_artist_id: seedArtistId || null,
    });
    if (!resp.ok) throw new Error(await resp.text());
    const data = await resp.json();
    handleNewToken(data);
    sessionId = data.session_id;
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;
    queuedToSpotify = new Set(); // Clear for new session

    applyQueue(queue);
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    showLoading(false);

    // Autopilot behavior on start
    if (radioMode === 'autopilot' && queue.length > 0) {
      await autoQueueNewTracks(queue);
    }
    if (autoSync && queue.length > 0) {
      await syncPlaylist();
    }
  } catch (e) {
    showLoading(false);
    showError(`Failed to start radio: ${e.message}`);
  }
}

async function takeOverPlayer() {
  closeSeedModal();
  showLoading(true);

  try {
    const resp = await API.takeOver(token);
    if (!resp.ok) {
      const respData = await resp.json();
      throw new Error(respData.detail || await resp.text());
    }
    const data = await resp.json();
    handleNewToken(data);
    sessionId = data.session_id;
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;
    queuedToSpotify = new Set(); // Clear for new session

    applyQueue(queue);
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    
    // Automatically turn on Live Override and Autopilot when taking over player
    if (!liveOverride) {
      liveOverride = true;
      updateLiveOverrideToggle();
    }
    setMode('autopilot');
    showToast('🚀 Autopilot and Live Override enabled');

    showLoading(false);
  } catch (e) {
    showLoading(false);
    showError(`Failed to take over player. ${e.message}`);
  }
}

// ─── Queue rendering ──────────────────────────────────────────────────────────

function applyQueue(tracks) {
  queue = tracks;
  if (tracks.length > 0 && !currentTrack) {
    setCurrentTrack(tracks[0]);
  }
  renderQueue();
}

function setCurrentTrack(track) {
  currentTrack = track;
  const el = document.getElementById('now-playing');
  el.querySelector('.np-art').src = track.image_url || '';
  el.querySelector('.np-art').style.display = track.image_url ? 'block' : 'none';
  el.querySelector('.np-title').textContent = track.name;
  el.querySelector('.np-artist').textContent = track.artist;
  el.querySelector('.np-album').textContent = track.album;

  const spotifyLink = el.querySelector('.np-open-spotify');
  if (track.spotify_url) {
    spotifyLink.href = track.spotify_url;
    spotifyLink.style.display = 'inline-flex';
  } else {
    spotifyLink.style.display = 'none';
  }
  el.classList.add('active');

  // Pulse animation on track change
  el.querySelector('.now-playing-card').classList.remove('pulse');
  void el.querySelector('.now-playing-card').offsetWidth; // reflow
  el.querySelector('.now-playing-card').classList.add('pulse');

  // Dynamic ambient background color based on track ID hash
  updateAmbientColor(track.id);
}

function updateAmbientColor(id) {
  if (!id) return;
  let h = 0;
  for (let i = 0; i < id.length; i++) {
    h = Math.imul(31, h) + id.charCodeAt(i) | 0;
  }
  const hue = Math.abs(h) % 360;
  const color = `hsla(${hue}, 70%, 25%, 0.5)`;
  document.documentElement.style.setProperty('--ambient', color);
}

function renderQueue() {
  const list = document.getElementById('queue-list');
  list.innerHTML = '';

  if (queue.length === 0) {
    list.innerHTML = '<li class="queue-empty">No tracks in queue</li>';
    return;
  }

  const currentQueueIds = new Set();

  queue.forEach((track, idx) => {
    currentQueueIds.add(track.id);
    const isNew = !lastQueueIds.has(track.id) && lastQueueIds.size > 0;
    
    const li = document.createElement('li');
    li.className = 'queue-item' + (idx === 0 ? ' queue-item--first' : '');
    li.innerHTML = `
      <div class="queue-item-header">
        <img class="qi-art" src="${track.image_url || ''}" alt="" onerror="this.src=''">
        <div class="qi-info">
          <span class="qi-name">${track.name} ${isNew ? '<span class="new-pill">New</span>' : ''}</span>
          <span class="qi-artist">${track.artist}</span>
        </div>
        <div class="qi-actions">
          <button class="qi-btn qi-btn--q qi-btn--preempt" title="Play Next in Spotify" data-id="${track.id}">⊕ Next</button>
          <button class="qi-btn qi-btn--q" title="Queue at End" data-id="${track.id}">⊕ End</button>
          ${track.spotify_url ? `<a class="qi-btn qi-btn--sp" href="${track.spotify_url}" target="_blank">▶</a>` : ''}
        </div>
      </div>
      <div class="qi-feedback-bar">
        <button class="qi-fb-btn" data-type="more_like_track" title="More Like This">👍</button>
        <button class="qi-fb-btn purple" data-type="more_like_artist" title="More Artist">🎤</button>
        <button class="qi-fb-btn danger" data-type="less_like_this" title="Skip / Dislike">👎</button>
        <button class="qi-fb-btn cyan" data-type="vibe_energetic" title="Energetic">⚡</button>
        <button class="qi-fb-btn cyan" data-type="vibe_chill" title="Chill">😌</button>
        <button class="qi-fb-btn amber" data-type="vibe_happy" title="Happy">😊</button>
        <button class="qi-fb-btn amber" data-type="vibe_sad" title="Melancholic">🌧</button>
      </div>
    `;

    li.querySelectorAll('.qi-fb-btn').forEach(btn => {
      btn.addEventListener('click', (e) => {
        e.stopPropagation();
        sendFeedback(btn.dataset.type, track, btn);
      });
    });

    li.querySelector('.qi-btn--preempt')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await addTrackToSpotifyQueue(track.id, e.currentTarget, true);
    });

    li.querySelector('.qi-btn--q:not(.qi-btn--preempt)')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await addTrackToSpotifyQueue(track.id, e.currentTarget, false);
    });

    // Click to set as "now playing" display
    li.addEventListener('click', () => setCurrentTrack(track));
    list.appendChild(li);
  });

  lastQueueIds = currentQueueIds;
}

// ─── Spotify Queue ────────────────────────────────────────────────────────────

async function fetchSpotifyQueue() {
  if (!token || !spotifyQueueExpanded || isFetchingSpotifyQueue) return;
  
  // Throttle to once every 5 seconds regardless of source (polling/interaction)
  const now = Date.now();
  if (now - lastFetchTimestamp < 5000) {
    console.debug('[Radio] fetchSpotifyQueue throttled.');
    return;
  }

  isFetchingSpotifyQueue = true;
  lastFetchTimestamp = now;

  try {
    const resp = await API.getSpotifyQueue(token);
    if (!resp.ok) return;
    const data = await resp.json();
    handleNewToken(data);
    renderSpotifyQueue(data.queue);
  } catch (e) {
    console.warn("Could not fetch Spotify queue", e);
  } finally {
    isFetchingSpotifyQueue = false;
  }
}

function renderSpotifyQueue(spotifyQueue) {
  const list = document.getElementById('spotify-queue-list');
  if (!list) return;

  if (!spotifyQueue || spotifyQueue.length === 0) {
    list.innerHTML = '<li class="queue-empty">Spotify queue is empty or inactive.</li>';
    return;
  }

  list.innerHTML = '';
  // Show next 10 tracks
  spotifyQueue.slice(0, 10).forEach((track) => {
    const li = document.createElement('li');
    li.className = 'queue-item';
    li.style.opacity = '0.85';
    li.style.borderStyle = 'dashed';
    
    li.innerHTML = `
      <div class="queue-item-header">
        <img class="qi-art" src="${track.image_url || ''}" alt="" onerror="this.src=''">
        <div class="qi-info">
          <span class="qi-name" style="font-size: 12px;">${track.name}</span>
          <span class="qi-artist" style="font-size: 10px;">${track.artist}</span>
        </div>
        <div class="qi-actions">
           ${track.spotify_url ? `<a class="qi-btn qi-btn--sp" href="${track.spotify_url}" target="_blank" style="padding: 2px 6px;">▶</a>` : ''}
        </div>
      </div>
    `;
    list.appendChild(li);
  });
}

// ─── Feedback ─────────────────────────────────────────────────────────────────

async function sendFeedback(type, track, btnElement) {
  if (!sessionId || !track) return;

  const isActiveClass = btnElement?.classList.contains('np-fb-btn') ? 'np-fb-btn--active' : 'qi-fb-btn--active';
  btnElement?.classList.add(isActiveClass);

  try {
    // If we're in autopilot and we dislike the *current* track, send a skip command to Spotify
    if (radioMode === 'autopilot' && type === 'less_like_this' && track.id === currentTrack?.id) {
       fetch(`/api/v1/radio/${sessionId}/skip?token=${token}`, { method: 'POST' }).catch(e => console.error("Skip err", e));
       showToast("⏭ Skipping track...");
    }

    const resp = await API.feedback(sessionId, token, {
      session_id: sessionId,
      track_id: track.id,
      artist_id: track.artist_id || '',
      track_name: track.name,
      artist_name: track.artist,
      feedback: type,
      auto_override: (radioMode === 'autopilot' && liveOverride), // Only let backend override playback if Autopilot is ON
    });
    if (!resp.ok) throw new Error(await resp.text());
    const data = await resp.json();
    handleNewToken(data);

    // Slide-in new tracks
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;
    renderQueue();
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    
    // Autopilot logic: If liveOverride is ON, backend handles the push. 
    // If OFF but Autopilot is on, we do it here. 
    if (radioMode === 'autopilot' && queue.length > 0 && !liveOverride) {
      console.log(`[Autopilot] Processing feedback effect via frontend queueAll.`);
      let tracksToQueue = [];

      // 1. Manual Like: Always push the track the user just interacted with (if not currently playing)
      // This ensures that even if it was previously auto-queued, it survives as a priority append/re-add.
      if (type.startsWith('more_like') && track.id !== currentTrack?.id) {
        tracksToQueue.push(track);
      }

      // 2. Refill: Add 3 new recommendations if queue is low OR if user just Liked something
      const qSize = (data.spotify_queue_size !== undefined) ? data.spotify_queue_size : 99;
      if (qSize < 4 || type.startsWith('more_like')) {
        const recommendations = queue.filter(t => !queuedToSpotify.has(t.id));
        const selection = recommendations.filter(t => !tracksToQueue.find(ex => ex.id === t.id)).slice(0, 3);
        tracksToQueue = [...tracksToQueue, ...selection];
      }

      if (tracksToQueue.length > 0) {
        const newIds = tracksToQueue.map(t => t.id).filter(id => id);
        console.log(`[Autopilot] Autopilot selected ${newIds.length} tracks to queue.`, newIds);
        showToast(feedbackLabel(type) + " — Queuing...");
        try {
          // Bypassing autoQueueNewTracks helper to allow the "Like" track push even if in set
          console.log(`[Autopilot] Autopilot triggering queueAll with ${newIds.length} tracks...`);
          const qResp = await API.queueAll(sessionId, token, newIds);
          if (!qResp.ok) {
            const errTxt = await qResp.text();
            console.warn(`[Autopilot] push failed: ${errTxt}`);
            throw new Error(errTxt);
          }
          const qData = await qResp.json();
          handleNewToken(qData);
          if (qData.added > 0) {
            console.log(`[Autopilot] queueAll successful. ${qData.added} added.`);
            newIds.forEach(id => queuedToSpotify.add(id));
            setTimeout(fetchSpotifyQueue, 1500);
          } else {
            console.log('[Autopilot] queueAll returned 0 added tracks. Spotify might have reached a limit or device is inactive.');
          }
        } catch (e) { 
          console.error("[Autopilot] Push failed", e); 
          showToast(`🤖 Autopilot queue failed: ${e.message}`, true);
        }
      } else {
        console.log('[Autopilot] No new tracks to queue (all current suggestions already in queuedToSpotify set).');
        showToast(feedbackLabel(type) + " — Suggestions updated.");
      }
    } else {
      showToast(feedbackLabel(type) + (radioMode === 'autopilot' ? " — Queue synced." : " — Suggestions updated."));
    }
    
    if (autoSync && queue.length > 0) {
      await syncPlaylist();
    }
    // Refresh the real queue view soon
    setTimeout(fetchSpotifyQueue, 2000);
  } catch (e) {
    showToast(`⚠ Feedback failed: ${e.message}`, true);
  } finally {
    const isActiveClass = btnElement?.classList.contains('np-fb-btn') ? 'np-fb-btn--active' : 'qi-fb-btn--active';
    setTimeout(() => btnElement?.classList.remove(isActiveClass), 800);
  }
}

function feedbackLabel(type) {
  const labels = {
    more_like_track:  '👍 More like this track',
    more_like_artist: '🎤 More from this artist',
    less_like_this:   '👎 Less like this',
    vibe_energetic:   '⚡ More energetic',
    vibe_chill:       '😌 More chill',
    vibe_happy:       '😊 More upbeat',
    vibe_sad:         '🌧 More melancholic',
  };
  return labels[type] || type;
}

// ─── Auto-queue helpers ───────────────────────────────────────────────────────

/**
 * Push only tracks not yet added to Spotify queue.
 * Updates queuedToSpotify set so re-runs don't duplicate.
 */
async function autoQueueNewTracks(tracks) {
  if (!sessionId) return;
  const newIds = tracks.map(t => t.id).filter(id => id && !queuedToSpotify.has(id));
  if (newIds.length === 0) return;

  try {
    console.log(`[AutoQueue] Sending ${newIds.length} tracks to Spotify:`, newIds);
    const resp = await API.queueAll(sessionId, token, newIds);
    const data = await resp.json();
    handleNewToken(data);
    if (data.added > 0) {
      newIds.forEach(id => queuedToSpotify.add(id));
      showToast(`🤖 Auto-queued ${data.added} track${data.added > 1 ? 's' : ''} in Spotify`);
      // Refresh the real queue view
      setTimeout(fetchSpotifyQueue, 1500); 
    }
    if (data.failed > 0) {
      showToast(`⚠ ${data.failed} track(s) couldn't be queued — is Spotify open?`, true);
    }
  } catch(e) {
    console.warn('[AutoQueue] Failed:', e);
  }
}

async function addTrackToSpotifyQueue(trackId, btnEl, preempt = false) {
  if (!sessionId) return;
  try {
    btnEl?.classList.add('loading');
    const resp = await API.addToQueue(sessionId, token, { track_id: trackId, preempt });
    const data = await resp.json();
    handleNewToken(data);
    
    if (!resp.ok) {
      showToast(`⚠ ${data.detail || 'Could not add to queue'}`, true);
    } else {
      const posText = data.position > 0 ? ` (at position ${data.position})` : '';
      if (data.preempted) {
        showToast('🚀 Playing Next! New queue synced.');
      } else {
        showToast(`✅ Added to end of queue${posText}`);
      }
      // Refresh the real queue view
      setTimeout(fetchSpotifyQueue, 1500);
    }
  } catch(e) {
    showToast(`⚠ ${e.message}`, true);
  } finally {
    setTimeout(() => btnEl?.classList.remove('loading'), 600);
  }
}

async function queueAllToSpotify() {
  if (!sessionId || queue.length === 0) return;
  const btn = document.getElementById('btn-queue-all');
  btn.classList.add('loading');
  const ids = queue.map(t => t.id).filter(Boolean);
  try {
    const resp = await API.queueAll(sessionId, token, ids);
    const data = await resp.json();
    handleNewToken(data);
    showToast(`✅ Added ${data.added} tracks to Spotify queue`);
  } catch(e) {
    showToast(`⚠ ${e.message}`, true);
  } finally {
    btn.classList.remove('loading');
  }
}

async function syncPlaylist() {
  if (!sessionId || queue.length === 0) return;
  const btn = document.getElementById('btn-sync-playlist');
  btn.classList.add('loading');
  const ids = queue.map(t => t.id).filter(Boolean);
  try {
    const resp = await API.syncPlaylist(sessionId, token, ids);
    const data = await resp.json();
    handleNewToken(data);
    if (data.playlist_url) {
      syncedTracks = ids;
      showToast(`✅ Playlist synced (${data.track_count} tracks)`);
      const openBtn = document.getElementById('btn-open-playlist');
      openBtn.href = data.playlist_url;
      openBtn.style.display = 'inline-flex';
    }
  } catch(e) {
    showToast(`⚠ ${e.message}`, true);
  } finally {
    btn.classList.remove('loading');
  }
}

// ─── State sidebar ────────────────────────────────────────────────────────────

function updateStateSidebar(state) {
  if (!state) return;
  const tf = state.target_features || {};

  setBar('bar-energy',     tf.energy);
  setBar('bar-valence',    tf.valence);
  setBar('bar-danceability', tf.danceability);

  document.getElementById('seeds-track-count').textContent  = (state.seed_tracks || []).length;
  document.getElementById('seeds-artist-count').textContent = (state.seed_artists || []).length;
  document.getElementById('feedback-count').textContent     = state.feedback_count || 0;
  document.getElementById('liked-count').textContent        = (state.liked_tracks || []).length;
  document.getElementById('disliked-count').textContent     = (state.disliked_tracks || []).length;
}

function setBar(id, value) {
  const bar = document.getElementById(id);
  if (!bar) return;
  
  // The value display element has an id like 'energy-val' for 'bar-energy'
  const valId = id.replace('bar-', '') + '-val';
  const valEl = document.getElementById(valId);
  
  if (value === null || value === undefined) {
    bar.style.width = '0%';
    if (valEl) valEl.textContent = '–';
  } else {
    bar.style.width = `${Math.round(value * 100)}%`;
    if (valEl) valEl.textContent = Math.round(value * 100) + '%';
  }
}

// ─── Helpers ──────────────────────────────────────────────────────────────────

function showLoading(on) {
  document.getElementById('loading-overlay').style.display = on ? 'flex' : 'none';
}

function showError(msg) {
  const el = document.getElementById('error-banner');
  el.innerHTML = msg;
  el.style.display = 'block';
}

function showFallbackBanner(on) {
  document.getElementById('fallback-banner').style.display = on ? 'flex' : 'none';
}

function showToast(msg, isError = false) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.className = 'toast' + (isError ? ' toast--error' : '');
  t.classList.add('show');
  setTimeout(() => t.classList.remove('show'), 3000);
}

let debounceTimer;
function debounce(fn, delay) {
  return () => {
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(fn, delay);
  };
}

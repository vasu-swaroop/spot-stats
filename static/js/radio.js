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
  addToQueue:   (sid, token, tid) => fetch(`/api/v1/radio/${sid}/add-to-queue?token=${token}&track_id=${tid}`, { method: 'POST' }),
  queueAll:     (sid, token, ids) => fetch(`/api/v1/radio/${sid}/queue-all?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(ids) }),
  syncPlaylist: (sid, token, ids) => fetch(`/api/v1/radio/${sid}/sync-playlist?token=${token}`, { method: 'POST', headers: {'Content-Type':'application/json'}, body: JSON.stringify(ids) }),
  state:        (sid)           => fetch(`/api/v1/radio/${sid}/state`),
  end:          (sid)           => fetch(`/api/v1/radio/${sid}`, { method: 'DELETE' }),
  search:       (token, q)      => fetch(`/api/v1/radio/search-seed?token=${token}&query=${encodeURIComponent(q)}`),
};

// ─── State ───────────────────────────────────────────────────────────────────

let sessionId    = null;
let queue        = [];   // RadioTrack[]
let currentTrack = null; // the "now playing" display track
let fallbackMode = false;
let token        = null;
let syncedTracks = [];   // track IDs currently in the managed playlist
let autoQueue    = true; // automatically push new recs to Spotify queue
let autoSync     = false; // automatically sync current queue to a managed Spotify playlist
let liveOverride = false; // dynamically replace entire upcoming queue
let queuedToSpotify = new Set(); // track IDs already added to Spotify queue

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
  updateAutoQueueToggle();
  updateAutoSyncToggle();
  updateLiveOverrideToggle();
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

  // Auto-queue toggle
  document.getElementById('btn-auto-queue-toggle').addEventListener('click', () => {
    autoQueue = !autoQueue;
    updateAutoQueueToggle();
    showToast(autoQueue ? '🤖 Auto-queue ON' : '🤖 Auto-queue OFF');
  });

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
  document.getElementById('btn-add-queue').addEventListener('click', addCurrentToSpotifyQueue);
  document.getElementById('btn-queue-all').addEventListener('click', queueAllToSpotify);
  document.getElementById('btn-sync-playlist').addEventListener('click', syncPlaylist);
}

function updateAutoQueueToggle() {
  const btn = document.getElementById('btn-auto-queue-toggle');
  if (!btn) return;
  btn.textContent = autoQueue ? '🤖 Auto-Queue: ON' : '🤖 Auto-Queue: OFF';
  btn.style.background = autoQueue ? 'rgba(29,185,84,0.2)' : 'transparent';
  btn.style.borderColor = autoQueue ? 'rgba(29,185,84,0.5)' : '';
  btn.style.color = autoQueue ? '#1db954' : '';
}

function updateAutoSyncToggle() {
  const btn = document.getElementById('btn-auto-sync-toggle');
  if (!btn) return;
  btn.textContent = autoSync ? '🔄 Auto-Sync: ON' : '🔄 Auto-Sync: OFF';
  btn.style.background = autoSync ? 'rgba(124,58,237,0.2)' : 'transparent';
  btn.style.borderColor = autoSync ? 'rgba(124,58,237,0.5)' : '';
  btn.style.color = autoSync ? '#7c3aed' : '';
}

function updateLiveOverrideToggle() {
  const btn = document.getElementById('btn-live-override-toggle');
  if (!btn) return;
  btn.textContent = liveOverride ? '🚀 Live Override: ON' : '🚀 Live Override: OFF';
  btn.style.background = liveOverride ? 'rgba(239,68,68,0.2)' : 'transparent';
  btn.style.borderColor = liveOverride ? 'rgba(239,68,68,0.5)' : '';
  btn.style.color = liveOverride ? '#ef4444' : '';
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
    sessionId = data.session_id;
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;

    applyQueue(queue);
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    showLoading(false);

    // Auto-queue/sync tasks
    if (autoQueue && queue.length > 0) {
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
    sessionId = data.session_id;
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;

    applyQueue(queue);
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    
    // Automatically turn on Live Override when taking over
    if (!liveOverride) {
      liveOverride = true;
      updateLiveOverrideToggle();
      showToast('🚀 Live Override automatically enabled');
    }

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
}

function renderQueue() {
  const list = document.getElementById('queue-list');
  list.innerHTML = '';

  if (queue.length === 0) {
    list.innerHTML = '<li class="queue-empty">No tracks in queue</li>';
    return;
  }

  queue.forEach((track, idx) => {
    const li = document.createElement('li');
    li.className = 'queue-item' + (idx === 0 ? ' queue-item--first' : '');
    li.innerHTML = `
      <div class="queue-item-header">
        <img class="qi-art" src="${track.image_url || ''}" alt="" onerror="this.src=''">
        <div class="qi-info">
          <span class="qi-name">${track.name}</span>
          <span class="qi-artist">${track.artist}</span>
        </div>
        <div class="qi-actions">
          <button class="qi-btn qi-btn--q" title="Add to Spotify queue" data-id="${track.id}">⊕ Queue</button>
          ${track.spotify_url ? `<a class="qi-btn qi-btn--sp" href="${track.spotify_url}" target="_blank">▶ Spotify</a>` : ''}
        </div>
      </div>
      <div class="qi-feedback-bar">
        <button class="qi-fb-btn" data-type="more_like_track" title="More Like This">👍</button>
        <button class="qi-fb-btn purple" data-type="more_like_artist" title="More Artist">🎤</button>
        <button class="qi-fb-btn danger" data-type="less_like_this" title="Less Like This">👎</button>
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

    li.querySelector('.qi-btn--q')?.addEventListener('click', async (e) => {
      e.stopPropagation();
      await addTrackToSpotifyQueue(track.id, e.currentTarget);
    });

    // Click to set as "now playing" display
    li.addEventListener('click', () => setCurrentTrack(track));
    list.appendChild(li);
  });
}

// ─── Feedback ─────────────────────────────────────────────────────────────────

async function sendFeedback(type, track, btnElement) {
  if (!sessionId || !track) return;

  const isActiveClass = btnElement?.classList.contains('np-fb-btn') ? 'np-fb-btn--active' : 'qi-fb-btn--active';
  btnElement?.classList.add(isActiveClass);

  try {
    const resp = await API.feedback(sessionId, token, {
      session_id: sessionId,
      track_id: track.id,
      artist_id: track.artist_id || '',
      track_name: track.name,
      artist_name: track.artist,
      feedback: type,
      auto_override: liveOverride,
    });
    if (!resp.ok) throw new Error(await resp.text());
    const data = await resp.json();

    // Slide-in new tracks
    queue = data.queue || [];
    fallbackMode = data.fallback_mode;
    renderQueue();
    updateStateSidebar(data.state);
    showFallbackBanner(fallbackMode);
    showToast(feedbackLabel(type));

    // Auto-queue/sync tasks
    if (autoQueue && queue.length > 0) {
      await autoQueueNewTracks(queue);
    }
    if (autoSync && queue.length > 0) {
      await syncPlaylist();
    }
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
    const resp = await API.queueAll(sessionId, token, newIds);
    const data = await resp.json();
    if (data.added > 0) {
      newIds.forEach(id => queuedToSpotify.add(id));
      showToast(`🤖 Auto-queued ${data.added} track${data.added > 1 ? 's' : ''} in Spotify`);
    }
    if (data.failed > 0) {
      showToast(`⚠ ${data.failed} track(s) couldn't be queued — is Spotify open?`, true);
    }
  } catch(e) {
    console.warn('[AutoQueue] Failed:', e);
  }
}


async function addCurrentToSpotifyQueue() {
  if (!currentTrack || !sessionId) return;
  await addTrackToSpotifyQueue(currentTrack.id, document.getElementById('btn-add-queue'));
}

async function addTrackToSpotifyQueue(trackId, btnEl) {
  if (!sessionId) return;
  try {
    btnEl?.classList.add('loading');
    const resp = await API.addToQueue(sessionId, token, trackId);
    if (!resp.ok) {
      const err = await resp.json();
      showToast(`⚠ ${err.detail || 'Could not add to queue'}`, true);
    } else {
      showToast('✅ Added to Spotify queue');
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
  if (value === null || value === undefined) {
    bar.style.width = '0%';
    bar.parentElement.querySelector('.bar-label-val').textContent = '–';
  } else {
    bar.style.width = `${Math.round(value * 100)}%`;
    bar.parentElement.querySelector('.bar-label-val').textContent = Math.round(value * 100) + '%';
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

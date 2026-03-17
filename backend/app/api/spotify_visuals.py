from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from common_utils.spotify_visuals import mood_pie_from_tracks, mood_timeline_figure, radar_for_track

try:
    from common_utils.spotify_ml import example_workflow
except Exception:
    example_workflow = None

router = APIRouter()


@router.get("/spotify_visuals", response_class=HTMLResponse, include_in_schema=False)
def spotify_visuals_page():
    """Serve a simple HTML page with multiple Plotly visualizations and hide/show controls.

    This endpoint uses small sample data; for production you can POST user tracks
    and render the same HTML.
    """
    sample_tracks = [
        {"name": "Track A", "valence": 0.8, "energy": 0.7, "danceability": 0.6, "tempo": 120},
        {"name": "Track B", "valence": 0.2, "energy": 0.2, "danceability": 0.3, "tempo": 70},
        {"name": "Track C", "valence": 0.6, "energy": 0.3, "acousticness": 0.7, "tempo": 80},
        {"name": "Track D", "valence": 0.9, "energy": 0.85, "danceability": 0.9, "tempo": 128},
    ]

    # core visuals
    pie_fig = mood_pie_from_tracks(sample_tracks)
    timeline_fig = mood_timeline_figure([dict(t, **{}) for t in sample_tracks])
    radar_fig = radar_for_track(sample_tracks[0])

    # optional ML visuals
    ml_html = ""
    if example_workflow is not None:
        try:
            out = example_workflow(sample_tracks)
            pca_html = out["figures"]["pca"].to_html(include_plotlyjs=False, full_html=False)
            fi_html = ""
            if "feature_importance" in out["figures"]:
                fi_html = out["figures"]["feature_importance"].to_html(include_plotlyjs=False, full_html=False)
            cm_html = ""
            if "confusion_matrix" in out["figures"]:
                cm_html = out["figures"]["confusion_matrix"].to_html(include_plotlyjs=False, full_html=False)
            ml_html = f"<h3>ML Visualizations</h3>{pca_html}{fi_html}{cm_html}"
        except Exception:
            ml_html = "<p><em>ML visualizations unavailable (missing dependencies or runtime error).</em></p>"
    else:
        ml_html = "<p><em>ML visualizations disabled (example_workflow not importable).</em></p>"

    # Build HTML with toggle buttons
    html = f"""
    <!doctype html>
    <html>
      <head>
        <meta charset="utf-8" />
        <title>Spotify Mood Visuals</title>
        <script src="https://cdn.plot.ly/plotly-2.24.1.min.js"></script>
        <style>
          body {{ font-family: Arial, sans-serif; margin: 24px; }}
          .viz-section {{ border: 1px solid #eee; padding: 12px; margin-bottom: 12px; }}
          .viz-header {{ display:flex; align-items:center; justify-content:space-between }}
          .toggle-btn {{ margin-left:8px; }}
        </style>
      </head>
      <body>
        <h1>Spotify Mood Visualizations</h1>

        <div class="viz-section" id="pie_section">
          <div class="viz-header">
            <h2> Mood Distribution </h2>
            <div>
              <button onclick="toggle('pie_content')" class="toggle-btn">Hide / Show</button>
            </div>
          </div>
          <div id="pie_content">{pie_fig.to_html(include_plotlyjs=False, full_html=False)}</div>
        </div>

        <div class="viz-section" id="timeline_section">
          <div class="viz-header">
            <h2> Mood Timeline </h2>
            <div>
              <button onclick="toggle('timeline_content')" class="toggle-btn">Hide / Show</button>
            </div>
          </div>
          <div id="timeline_content">{timeline_fig.to_html(include_plotlyjs=False, full_html=False)}</div>
        </div>

        <div class="viz-section" id="radar_section">
          <div class="viz-header">
            <h2> Track Radar (first track) </h2>
            <div>
              <button onclick="toggle('radar_content')" class="toggle-btn">Hide / Show</button>
            </div>
          </div>
          <div id="radar_content">{radar_fig.to_html(include_plotlyjs=False, full_html=False)}</div>
        </div>

        <div class="viz-section" id="ml_section">
          <div class="viz-header">
            <h2> ML Exploration </h2>
            <div>
              <button onclick="toggle('ml_content')" class="toggle-btn">Hide / Show</button>
            </div>
          </div>
          <div id="ml_content">{ml_html}</div>
        </div>

        <script>
          function toggle(id) {{
            const el = document.getElementById(id);
            if (!el) return;
            el.style.display = (el.style.display === 'none') ? 'block' : 'none';
          }}
        </script>
      </body>
    </html>
    """

    return HTMLResponse(content=html)

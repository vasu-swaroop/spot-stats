"""ML helpers to explore Spotify audio-features and mood-classification.

This module provides utilities to prepare datasets, run dimensionality
reduction (PCA/UMAP), train a few baseline classifiers (RandomForest,
LogisticRegression, SVC), and produce Plotly visualizations useful for
understanding feature separability and classifier performance.

Design notes:
- Input is a list of track dicts. If tracks don't contain a `mood_label`, the
  rule-based mapper in `spotify_mood.map_tracks_to_moods` will be used to
  generate labels (so you can use this as a quick prototype even without
  human-labelled moods).
- All plotting functions return Plotly figures (so they can be embedded in
  HTML endpoints or saved to disk).
"""

from typing import List, Dict, Tuple, Optional

import numpy as np
import pandas as pd

import plotly.express as px
import plotly.graph_objects as go

from sklearn.decomposition import PCA
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.svm import SVC
from sklearn.model_selection import cross_val_score, train_test_split
from sklearn.metrics import confusion_matrix, roc_auc_score, roc_curve

try:
    import umap
except Exception as e:
    print(f"⚠️ UMAP not available, using PCA only: {e}")
    import logging

    logging.warning(f"Failed to import umap: {e}")
    umap = None  # optional - fall back to PCA fallback if needed

from .spotify_mood import map_tracks_to_moods


DEFAULT_FEATURE_KEYS = [
    "valence",
    "energy",
    "danceability",
    "acousticness",
    "instrumentalness",
    "tempo",
]


def _extract_feature_df(
    tracks: List[Dict], feature_keys: Optional[List[str]] = None
) -> pd.DataFrame:
    """Return a pandas DataFrame with feature columns extracted from track dicts.

    Missing features are filled with 0.0. Tempo is left as-is (bpm).
    """
    keys = feature_keys or DEFAULT_FEATURE_KEYS
    rows = []
    for t in tracks:
        features = (
            t.get("audio_features") if isinstance(t.get("audio_features"), dict) else t
        )
        row = {k: float(features.get(k, 0.0) or 0.0) for k in keys}
        rows.append(row)
    return pd.DataFrame(rows)


def prepare_dataset(
    tracks: List[Dict],
    feature_keys: Optional[List[str]] = None,
    label_key: str = "mood_label",
    use_rule_labels: bool = True,
) -> Tuple[pd.DataFrame, pd.Series]:
    """Prepare X,y from track dicts.

    If `label_key` is missing and `use_rule_labels` is True, the rule-based
    `map_tracks_to_moods` will be used to generate labels.
    """
    df = _extract_feature_df(tracks, feature_keys)

    # ensure tempo normalization (simple clip and scale similar to visuals)
    if "tempo" in df.columns:
        df["tempo_norm"] = df["tempo"].apply(
            lambda t: min(max((t - 50.0) / 150.0, 0.0), 1.0) if t else 0.0
        )
        # keep both tempo and tempo_norm for flexibility

    labels = []
    for t in tracks:
        label = t.get(label_key)
        labels.append(label)

    if any(lbl is None for lbl in labels) and use_rule_labels:
        mapped = map_tracks_to_moods(tracks)
        labels = [m.get("mood_label") for m in mapped]

    y = pd.Series(labels)
    return df, y


def run_pca(
    df: pd.DataFrame, n_components: int = 2, feature_cols: Optional[List[str]] = None
) -> np.ndarray:
    cols = feature_cols or [c for c in df.columns if c != "tempo"]
    p = PCA(n_components=n_components)
    X = df[cols].fillna(0.0).values
    emb = p.fit_transform(X)
    return emb


def run_umap(
    df: pd.DataFrame,
    n_components: int = 2,
    feature_cols: Optional[List[str]] = None,
    **kwargs,
) -> np.ndarray:
    if umap is None:
        raise RuntimeError(
            "umap-learn is not installed; install umap-learn to use UMAP embeddings"
        )
    cols = feature_cols or [c for c in df.columns if c != "tempo"]
    reducer = umap.UMAP(n_components=n_components, **kwargs)
    X = df[cols].fillna(0.0).values
    emb = reducer.fit_transform(X)
    return emb


def plot_embedding(
    embedding: np.ndarray, labels: List[str], title: str = "Embedding"
) -> go.Figure:
    df = pd.DataFrame({"x": embedding[:, 0], "y": embedding[:, 1], "label": labels})
    fig = px.scatter(df, x="x", y="y", color="label", hover_data=["label"], title=title)
    return fig


def train_baseline_classifiers(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    random_state: int = 42,
) -> Dict[str, Dict]:
    """Train a few baseline classifiers and return models + metrics.

    Returned dict contains per-model: model object, cross-val accuracy, test accuracy,
    and predicted probabilities (if available) for the test set.
    """
    # choose feature columns
    feature_cols = [c for c in X.columns if c != "tempo"]
    Xf = X[feature_cols].fillna(0.0)

    X_train, X_test, y_train, y_test = train_test_split(
        Xf, y, test_size=test_size, stratify=y, random_state=random_state
    )

    results = {}

    # Random Forest
    rf = RandomForestClassifier(n_estimators=200, random_state=random_state)
    cv = cross_val_score(rf, Xf, y, cv=5, scoring="accuracy")
    rf.fit(X_train, y_train)
    rf_test_acc = rf.score(X_test, y_test)
    results["RandomForest"] = {
        "model": rf,
        "cv_accuracy": float(cv.mean()),
        "test_accuracy": float(rf_test_acc),
    }

    # Logistic Regression (multinomial)
    lr = LogisticRegression(
        max_iter=2000,
        multi_class="multinomial",
        solver="lbfgs",
        random_state=random_state,
    )
    cv = cross_val_score(lr, Xf, y, cv=5, scoring="accuracy")
    lr.fit(X_train, y_train)
    lr_test_acc = lr.score(X_test, y_test)
    results["LogisticRegression"] = {
        "model": lr,
        "cv_accuracy": float(cv.mean()),
        "test_accuracy": float(lr_test_acc),
    }

    # SVC (probability may be slow but useful)
    svc = SVC(probability=True, kernel="rbf", random_state=random_state)
    cv = cross_val_score(svc, Xf, y, cv=5, scoring="accuracy")
    svc.fit(X_train, y_train)
    svc_test_acc = svc.score(X_test, y_test)
    results["SVC"] = {
        "model": svc,
        "cv_accuracy": float(cv.mean()),
        "test_accuracy": float(svc_test_acc),
    }

    # attach test split and y for further analysis
    results["_meta"] = {
        "X_test": X_test,
        "y_test": y_test,
        "feature_cols": feature_cols,
    }
    return results


def plot_feature_importances(
    model, feature_names: List[str], top_n: int = 20, title: str = "Feature importances"
) -> go.Figure:
    if not hasattr(model, "feature_importances_"):
        raise ValueError("Model does not expose feature_importances_")
    importances = model.feature_importances_
    df = pd.DataFrame({"feature": feature_names, "importance": importances})
    df = df.sort_values("importance", ascending=False).head(top_n)
    fig = px.bar(df, x="importance", y="feature", orientation="h", title=title)
    fig.update_layout(yaxis=dict(autorange="reversed"))
    return fig


def plot_confusion_matrix_heatmap(
    y_true: List[str], y_pred: List[str], title: str = "Confusion Matrix"
) -> go.Figure:
    labels = sorted(list(set(y_true) | set(y_pred)))
    cm = confusion_matrix(y_true, y_pred, labels=labels)
    fig = go.Figure(data=go.Heatmap(z=cm, x=labels, y=labels, colorscale="Viridis"))
    fig.update_layout(title=title, xaxis_title="Predicted", yaxis_title="True")
    return fig


def example_workflow(tracks: List[Dict]):
    """A small end-to-end example: prepare, embed, train classifiers, and produce figures.

    Returns a dict of figures and training results.
    """
    df, y = prepare_dataset(tracks)
    # use normalized tempo if present
    if "tempo_norm" in df.columns:
        feature_cols = [
            c for c in df.columns if c in DEFAULT_FEATURE_KEYS or c == "tempo_norm"
        ]
    else:
        feature_cols = [c for c in df.columns if c in DEFAULT_FEATURE_KEYS]

    emb = run_pca(df[feature_cols], n_components=2)
    fig_pca = plot_embedding(
        emb, y.tolist(), title="PCA of audio-features (rule-labels)"
    )

    figs = {"pca": fig_pca}

    # try UMAP if available
    if umap is not None:
        try:
            emb_u = run_umap(df[feature_cols], n_components=2)
            figs["umap"] = plot_embedding(
                emb_u, y.tolist(), title="UMAP of audio-features (rule-labels)"
            )
        except Exception:
            pass

    results = train_baseline_classifiers(df[feature_cols], y)

    # add feature importance if RF present
    try:
        rf = results["RandomForest"]["model"]
        figs["feature_importance"] = plot_feature_importances(
            rf, results["_meta"]["feature_cols"]
        )
    except Exception:
        pass

    # confusion matrix for best model (by test_accuracy)
    best_name = max(
        [k for k in results.keys() if k != "_meta"],
        key=lambda n: results[n]["test_accuracy"],
    )
    best_model = results[best_name]["model"]
    X_test = results["_meta"]["X_test"]
    y_test = results["_meta"]["y_test"]
    y_pred = best_model.predict(X_test)
    figs["confusion_matrix"] = plot_confusion_matrix_heatmap(
        y_test.tolist(), y_pred.tolist(), title=f"Confusion matrix ({best_name})"
    )

    return {"figures": figs, "results": results}


if __name__ == "__main__":
    # tiny smoke example using spotify_visuals sample
    sample_tracks = [
        {
            "name": "Track A",
            "valence": 0.8,
            "energy": 0.7,
            "danceability": 0.6,
            "tempo": 120,
        },
        {
            "name": "Track B",
            "valence": 0.2,
            "energy": 0.2,
            "danceability": 0.3,
            "tempo": 70,
        },
        {
            "name": "Track C",
            "valence": 0.6,
            "energy": 0.3,
            "acousticness": 0.7,
            "tempo": 80,
        },
        {
            "name": "Track D",
            "valence": 0.9,
            "energy": 0.85,
            "danceability": 0.9,
            "tempo": 128,
        },
    ]
    out = example_workflow(sample_tracks)
    # write debug html for PCA
    out["figures"]["pca"].write_html("./debug_spotify_pca.html", include_plotlyjs="cdn")
    print("Wrote ./debug_spotify_pca.html")

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict

import joblib
from sklearn.ensemble import (
    GradientBoostingClassifier,
    RandomForestClassifier,
    RandomForestRegressor,
)
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import GroupShuffleSplit

from app.ml.data_generator import generate_synthetic_dataset
from app.ml.features import FEATURE_NAMES

ARTIFACTS_DIR = Path(__file__).resolve().parent / "artifacts"
DEFAULT_MODEL_PATH = ARTIFACTS_DIR / "model_bundle.joblib"
DEFAULT_METRICS_PATH = ARTIFACTS_DIR / "metrics.json"


def _eval_classifier(name: str, clf: Any, X_test, y_test) -> Dict[str, Any]:
    y_pred = clf.predict(X_test)
    y_prob = clf.predict_proba(X_test)[:, 1]
    return {
        "algorithm": name,
        "accuracy": round(float(accuracy_score(y_test, y_pred)), 4),
        "precision": round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        "roc_auc": round(float(roc_auc_score(y_test, y_prob)), 4),
        "confusion_matrix": confusion_matrix(y_test, y_pred).tolist(),
    }


def train_and_save_models(
    model_path: Path = DEFAULT_MODEL_PATH,
    metrics_path: Path = DEFAULT_METRICS_PATH,
    n_samples: int = 7500,
    random_state: int = 42,
) -> Dict[str, Any]:
    """
    Train and compare RandomForestClassifier vs GradientBoostingClassifier using
    asset-episode grouped train/test split to prevent data leakage, plus RandomForestRegressor for RUL.
    """
    df = generate_synthetic_dataset(n_samples=n_samples, random_state=random_state)

    X = df[FEATURE_NAMES]
    y_cls = df["failure_label"]
    y_reg = df["rul_days"]
    groups = df["asset_episode_id"]

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.20, random_state=random_state)
    train_idx, test_idx = next(splitter.split(X, y_cls, groups))

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_cls_train, y_cls_test = y_cls.iloc[train_idx], y_cls.iloc[test_idx]
    y_reg_train, y_reg_test = y_reg.iloc[train_idx], y_reg.iloc[test_idx]

    rf_clf = RandomForestClassifier(
        n_estimators=160,
        max_depth=12,
        min_samples_leaf=4,
        class_weight="balanced",
        random_state=random_state,
        n_jobs=-1,
    )
    rf_clf.fit(X_train, y_cls_train)
    rf_metrics = _eval_classifier("RandomForestClassifier", rf_clf, X_test, y_cls_test)

    gb_clf = GradientBoostingClassifier(
        n_estimators=140,
        learning_rate=0.08,
        max_depth=4,
        random_state=random_state,
    )
    gb_clf.fit(X_train, y_cls_train)
    gb_metrics = _eval_classifier("GradientBoostingClassifier", gb_clf, X_test, y_cls_test)

    # Select winning classifier by held-out ROC-AUC (with F1 tie-breaker)
    if (gb_metrics["roc_auc"], gb_metrics["f1_score"]) > (
        rf_metrics["roc_auc"],
        rf_metrics["f1_score"],
    ):
        selected_clf = gb_clf
        selected_metrics = gb_metrics
        selected_name = "GradientBoostingClassifier"
    else:
        selected_clf = rf_clf
        selected_metrics = rf_metrics
        selected_name = "RandomForestClassifier"

    regressor = RandomForestRegressor(
        n_estimators=160,
        max_depth=12,
        min_samples_leaf=4,
        random_state=random_state,
        n_jobs=-1,
    )
    regressor.fit(X_train, y_reg_train)
    y_reg_pred = regressor.predict(X_test)

    model_version = f"nexus-{selected_name.lower()[:2]}-v1.1.0"
    metrics: Dict[str, Any] = {
        "model_version": model_version,
        "selected_classifier": selected_name,
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "dataset": {
            "source": "Synthetic industrial degradation simulation (5 asset types, grouped episodes)",
            "split_strategy": "GroupShuffleSplit by asset_episode_id (80/20, leak-free)",
            "total_samples": int(len(df)),
            "train_samples": int(len(X_train)),
            "test_samples": int(len(X_test)),
            "positive_failure_rate": round(float(y_cls.mean()), 4),
            "limitation_note": (
                "Metrics reflect evaluation on held-out synthetic test split and do not "
                "guarantee real-world industrial accuracy without site-specific calibration."
            ),
        },
        "classifier": selected_metrics,
        "model_comparison": [rf_metrics, gb_metrics],
        "regressor": {
            "algorithm": "RandomForestRegressor",
            "mae_days": round(float(mean_absolute_error(y_reg_test, y_reg_pred)), 2),
            "rmse_days": round(float(root_mean_squared_error(y_reg_test, y_reg_pred)), 2),
            "r2_score": round(float(r2_score(y_reg_test, y_reg_pred)), 4),
        },
        "feature_importances": {
            name: round(float(imp), 4)
            for name, imp in sorted(
                zip(FEATURE_NAMES, selected_clf.feature_importances_),
                key=lambda item: item[1],
                reverse=True,
            )
        },
    }

    model_path.parent.mkdir(parents=True, exist_ok=True)
    bundle = {
        "model_version": model_version,
        "feature_names": FEATURE_NAMES,
        "classifier": selected_clf,
        "regressor": regressor,
        "metrics": metrics,
    }
    joblib.dump(bundle, model_path)
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    return metrics


if __name__ == "__main__":
    result = train_and_save_models()
    print(json.dumps(result, indent=2))

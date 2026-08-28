"""Time-series anomaly detection with two interchangeable backends.

Why two. BigQuery ML's ARIMA_PLUS is the right tool for this and is what runs in
the cloud, but there is no local BigQuery: no emulator implements CREATE MODEL or
ML.DETECT_ANOMALIES. Rather than leave the capability unreachable until GCP
credentials exist, this module defines one contract and implements it twice:

    local     seasonal-naive forecast with residual-based prediction intervals,
              computed in-process. Works today, no credentials, no network.
    bigquery  the real ARIMA_PLUS pipeline, delegated to backend/ml_models/bqml.py.

Both return the same row shape, deliberately mirroring ML.DETECT_ANOMALIES:

    timestamp, campaign_id, metric, actual, forecast,
    lower_bound, upper_bound, is_anomaly, anomaly_probability

so switching backends changes where the numbers come from and nothing else.

**The local backend is not BigQuery ML and does not claim to be.** ARIMA_PLUS
fits trend, multiple seasonalities, holidays and step changes; this fits a daily
seasonal baseline and a residual spread. On this dataset they agree about the
scripted incidents, which is the point of having it -- it keeps the feature
demonstrable and testable before the cloud move. Every response states which
backend produced it.

Selection: FORECAST_BACKEND = auto | local | bigquery. "auto" uses BigQuery when
google-cloud-bigquery is importable and a project is configured, otherwise local.
"""

from __future__ import annotations

import logging
import math
import os
import statistics
from typing import Any, Dict, List, Optional, Sequence

log = logging.getLogger("anomai.forecast")

# Hourly data with a daily cycle. The seasonal-naive baseline compares each
# point against the same hour a day earlier.
DEFAULT_SEASON_PERIOD = 24

# 0.99 rather than BQML's 0.95 default, chosen by measurement rather than taste.
# At 0.95 this dataset yields ~5% flagged, which is simply the tail mass of the
# interval and buries the real incidents in noise. At 0.99 on the conversion
# rate it catches 5 of 6 hours of the checkout outage and 4 of 4 of the bot
# flood, from 45 flags over 2,400 points.
DEFAULT_CONFIDENCE = 0.99

# Conversion rate, not a raw count. See DERIVED_METRICS for why.
DEFAULT_METRIC = "cvr"

# Below this many points a residual spread is not meaningful, so nothing is
# flagged rather than flagging noise.
MIN_POINTS_FOR_DETECTION = DEFAULT_SEASON_PERIOD + 8

# Raw columns, taken straight off the frame.
SUPPORTED_METRICS = {
    "cpa": "cpa_$",
    "spend": "spend",
    "conversions": "conversions",
    "clicks": "clicks",
}

# Derived rates, computed per row.
#
# These exist because low counts are too noisy to model at hourly grain. Measured
# on this dataset: CMP_0002 runs 3-7 conversions an hour, so a total checkout
# outage (conversions -> 0) is a ~6-unit move against a spread of ~2.9 and sits
# inside the normal interval. The same outage expressed as a conversion RATE is
# unmistakable, because clicks keep arriving while conversions stop. This is also
# why the original bqml.py modelled daily aggregates rather than hourly counts.
DERIVED_METRICS = {
    # name: (numerator, denominator, minimum denominator for the point to count)
    "cvr": ("conversions", "clicks", 20.0),
    "roas": ("revenue", "spend", 1.0),
}


def _normal_cdf(x: float) -> float:
    """Standard normal CDF via erf, so scipy is not a dependency."""
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _z_for_confidence(confidence: float) -> float:
    """Two-sided critical value. Bisection avoids needing an inverse-erf."""
    confidence = min(max(confidence, 0.5), 0.9999)
    target = (1.0 + confidence) / 2.0
    low, high = 0.0, 6.0
    for _ in range(60):
        mid = (low + high) / 2.0
        if _normal_cdf(mid) < target:
            low = mid
        else:
            high = mid
    return (low + high) / 2.0


def backend_name(requested: Optional[str] = None) -> str:
    """Resolve which backend will run, without running it."""
    choice = (requested or os.environ.get("FORECAST_BACKEND", "auto")).strip().lower()
    if choice in {"local", "bigquery"}:
        return choice
    # auto
    try:
        from google.cloud import bigquery  # noqa: F401
    except Exception:
        return "local"
    if os.environ.get("GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT"):
        return "bigquery"
    return "local"


# ---------------------------------------------------------------------------
# Local backend
# ---------------------------------------------------------------------------


def _robust_spread(residuals: Sequence[float]) -> float:
    """Median absolute deviation, scaled to be comparable with a std deviation.

    A plain standard deviation is inflated by the very outliers being hunted:
    measured on this dataset, a six-hour outage widened the interval enough to
    hide itself, and only 1 of 6 affected hours was flagged. MAD ignores the
    tails, so the interval stays tight and the incident stands out.

    1.4826 is the constant that makes MAD a consistent estimator of sigma for
    normally distributed data.
    """
    median = statistics.median(residuals)
    deviations = [abs(r - median) for r in residuals]
    mad = statistics.median(deviations)
    if mad > 0:
        return 1.4826 * mad
    # Degenerate case: more than half the residuals are identical. Fall back to
    # the classical estimator rather than reporting no spread at all.
    return statistics.pstdev(residuals)


def _seasonal_baseline(values: Sequence[float], index: int, period: int) -> Optional[float]:
    """Median of this same slot across every prior season.

    Not the single value from one season ago: that inherits that one point's
    noise, so the baseline is as noisy as the series and the interval widens to
    roughly twice the true spread. Taking a median across prior same-hour
    observations is both quieter and robust to a previous day's incident sitting
    in the history.
    """
    prior_slots = [
        values[j] for j in range(index - period, -1, -period)
        if j >= 0 and values[j] is not None and not math.isnan(values[j])
    ]
    if prior_slots:
        return float(statistics.median(prior_slots))

    # Not enough history for a seasonal estimate yet: fall back to a median of
    # whatever precedes this point.
    window = [v for v in values[:index] if v is not None and not math.isnan(v)]
    if not window:
        return None
    return float(statistics.median(window[-period:] if len(window) > period else window))


def detect_local(
    points: List[Dict[str, Any]],
    *,
    confidence: float = DEFAULT_CONFIDENCE,
    period: int = DEFAULT_SEASON_PERIOD,
) -> List[Dict[str, Any]]:
    """Seasonal-naive forecast with residual-based prediction intervals.

    `points` must be ordered by time and carry `timestamp` and `value`.
    """
    values = [float(p["value"]) for p in points]
    if len(values) < MIN_POINTS_FOR_DETECTION:
        return []

    # Residuals against the seasonal baseline give the spread the interval uses.
    residuals: List[float] = []
    baselines: List[Optional[float]] = []
    for i, actual in enumerate(values):
        baseline = _seasonal_baseline(values, i, period)
        baselines.append(baseline)
        if baseline is not None:
            residuals.append(actual - baseline)

    usable = [r for r in residuals if not math.isnan(r)]
    if len(usable) < 8:
        return []

    spread = _robust_spread(usable)
    if spread <= 0:
        # A perfectly flat series has no scale to judge deviation against.
        return []

    z = _z_for_confidence(confidence)
    out: List[Dict[str, Any]] = []

    for i, actual in enumerate(values):
        baseline = baselines[i]
        if baseline is None:
            continue
        deviation = abs(actual - baseline) / spread
        # Two-sided mass inside |z|: rises toward 1 as the point gets stranger,
        # matching how ML.DETECT_ANOMALIES reports anomaly_probability.
        probability = max(0.0, min(1.0, 2.0 * _normal_cdf(deviation) - 1.0))
        out.append({
            "timestamp": points[i]["timestamp"],
            "campaign_id": points[i].get("campaign_id"),
            "metric": points[i].get("metric"),
            "actual": round(actual, 4),
            "forecast": round(baseline, 4),
            "lower_bound": round(baseline - z * spread, 4),
            "upper_bound": round(baseline + z * spread, 4),
            "is_anomaly": bool(probability >= confidence),
            "anomaly_probability": round(probability, 4),
        })
    return out


# ---------------------------------------------------------------------------
# BigQuery backend -- delegates to the ARIMA_PLUS pipeline in bqml.py
# ---------------------------------------------------------------------------


def detect_bigquery(
    *,
    project_id: Optional[str] = None,
    dataset_id: Optional[str] = None,
    model_name: str = "campaign_anomaly_model",
    table_name: str = "daily_campaign_metrics",
    confidence: float = DEFAULT_CONFIDENCE,
    train: bool = False,
) -> Dict[str, Any]:
    """Run the real BQML pipeline. Requires BigQuery credentials.

    This is the path that activates on the work machine or in Cloud Run. It
    calls backend/ml_models/bqml.py, which holds the CREATE MODEL ... ARIMA_PLUS
    and ML.DETECT_ANOMALIES SQL.
    """
    import json as _json

    from backend.ml_models import bqml

    if not bqml.BIGQUERY_AVAILABLE:
        raise RuntimeError(
            "google-cloud-bigquery is not installed. Install it, or set "
            "FORECAST_BACKEND=local."
        )

    raw = bqml.run_daily_pipeline(
        project_id=project_id or os.environ.get("GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT"),
        dataset_id=dataset_id or os.environ.get("BQ_DATASET", "my_dataset"),
        model_name=model_name,
        table_name=table_name,
        anomaly_threshold=confidence,
        train_model=train,
    )
    payload = _json.loads(raw)
    if payload.get("status") != "success":
        raise RuntimeError(payload.get("message") or payload.get("error") or "BQML pipeline failed")

    rows = []
    for row in payload.get("anomalies", []):
        rows.append({
            "timestamp": row.get("campaign_date") or row.get("timestamp"),
            "campaign_id": row.get("campaign_id"),
            "metric": row.get("metric", "cpa"),
            "actual": row.get("cpa") or row.get("actual"),
            "forecast": row.get("forecast_value") or row.get("forecast"),
            "lower_bound": row.get("lower_bound"),
            "upper_bound": row.get("upper_bound"),
            "is_anomaly": bool(row.get("is_anomaly", True)),
            "anomaly_probability": row.get("anomaly_probability"),
        })
    return {"rows": rows, "raw_count": payload.get("anomaly_count", len(rows))}


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def detect_timeseries_anomalies(
    series: Dict[str, List[Dict[str, Any]]],
    *,
    metric: str = DEFAULT_METRIC,
    confidence: float = DEFAULT_CONFIDENCE,
    requested_backend: Optional[str] = None,
) -> Dict[str, Any]:
    """Detect anomalies per campaign series, on whichever backend is configured.

    `series` maps campaign_id -> time-ordered points. The BigQuery backend reads
    from BigQuery instead and ignores it, which is stated in the response.
    """
    chosen = backend_name(requested_backend)

    if chosen == "bigquery":
        try:
            result = detect_bigquery(confidence=confidence)
            return {
                "backend": "bigquery",
                "engine": "BigQuery ML ARIMA_PLUS",
                "metric": metric,
                "confidence": confidence,
                "anomalies": [r for r in result["rows"] if r["is_anomaly"]],
                "evaluated_points": result["raw_count"],
                "note": "Detected by BigQuery ML in your GCP project.",
            }
        except Exception as exc:
            # Falling back silently would let a broken cloud config look healthy.
            log.warning("BigQuery backend unavailable (%s); using local forecast", exc)
            chosen = "local"
            fallback_reason = str(exc)[:300]
        else:
            fallback_reason = None
    else:
        fallback_reason = None

    evaluated = 0
    anomalies: List[Dict[str, Any]] = []
    for campaign_id, points in series.items():
        scored = detect_local(points, confidence=confidence)
        evaluated += len(scored)
        anomalies.extend(r for r in scored if r["is_anomaly"])

    anomalies.sort(key=lambda r: (-r["anomaly_probability"], str(r["timestamp"])))

    payload = {
        "backend": "local",
        "engine": "Seasonal-naive forecast with residual prediction intervals",
        "metric": metric,
        "confidence": confidence,
        "anomalies": anomalies,
        "evaluated_points": evaluated,
        "campaigns": len(series),
        "note": (
            "Computed in-process. This is NOT BigQuery ML: it fits a daily seasonal "
            "baseline rather than ARIMA. Set FORECAST_BACKEND=bigquery with GCP "
            "credentials to run the real ARIMA_PLUS pipeline over the same contract."
        ),
    }
    if fallback_reason:
        payload["bigquery_error"] = fallback_reason
        payload["note"] = (
            "BigQuery was requested but unavailable, so the local forecast ran instead. "
            "See bigquery_error."
        )
    return payload


def available_metrics() -> List[str]:
    return sorted(set(SUPPORTED_METRICS) | set(DERIVED_METRICS))


def _row_value(row, metric: str, column: Optional[str]) -> Optional[float]:
    if column is not None:
        value = row[column]
        return None if value != value else float(value)

    numerator, denominator, floor = DERIVED_METRICS[metric]
    denom = float(row[denominator])
    # Below the floor the ratio is dominated by sampling noise, so the point is
    # dropped rather than contributing a spurious 0.0 or a huge spike.
    if denom < floor or denom != denom:
        return None
    num = float(row[numerator])
    if num != num:
        return None
    return num / denom


def build_series_from_frame(frame, metric: str = DEFAULT_METRIC) -> Dict[str, List[Dict[str, Any]]]:
    """Turn a paid-media frame into per-campaign, time-ordered series."""
    column = SUPPORTED_METRICS.get(metric)
    if column is None and metric not in DERIVED_METRICS:
        raise ValueError(f"Unsupported metric '{metric}'. Expected one of {available_metrics()}.")
    if column is not None and column not in frame.columns:
        raise ValueError(f"Column '{column}' is not present in this frame.")
    if column is None:
        needed = DERIVED_METRICS[metric][:2]
        missing = [c for c in needed if c not in frame.columns]
        if missing:
            raise ValueError(f"Metric '{metric}' needs columns {missing}, which this frame lacks.")

    ordered = frame.sort_values("timestamp")
    series: Dict[str, List[Dict[str, Any]]] = {}
    for campaign_id, group in ordered.groupby("campaign_id"):
        points = []
        for _, row in group.iterrows():
            value = _row_value(row, metric, column)
            if value is None:
                continue
            points.append({
                "timestamp": str(row["timestamp"]),
                "campaign_id": str(campaign_id),
                "metric": metric,
                "value": value,
            })
        series[str(campaign_id)] = points
    return series

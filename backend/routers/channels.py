"""Cross-channel dataset API.

Three endpoints:

  GET /api/channels                  the catalog: what each silo holds and why
  GET /api/channels/{key}            one channel: schema, live stats, sample rows
  GET /api/cross_channel_incidents   windows where several silos broke at once

The last one is the product thesis in one endpoint. Detecting a spend anomaly in
paid media is anomaly detection. Seeing that the same campaign, in the same hour,
also shows a 5xx spike in web analytics and leads stalling in CRM is what makes
it one incident with a root cause instead of three disconnected alerts.
"""

from __future__ import annotations

import functools
import logging
import os
from typing import Any, Dict, List, Optional

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException

from backend.auth import allowed_campaigns, current_user
from backend.database.channels import CHANNELS, CHANNEL_ORDER, channel_catalog

log = logging.getLogger("anomai.channels")

router = APIRouter(prefix="/api", tags=["channels"])

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

# --- Detection thresholds --------------------------------------------------
# Deliberately explicit and channel-specific: each silo signals distress in its
# own vocabulary, which is precisely why they cannot share one rule.
PAID_DEAD_FUNNEL_SPEND = 150.0     # USD burned in a window with zero conversions
PAID_BOT_CLICK_MULTIPLE = 5.0      # clicks vs the campaign's own median
WEB_OUTAGE_5XX_RATE = 0.40         # share of requests failing
WEB_BOUNCE_CEILING = 0.90
CRM_CHURN_CEILING = 0.70
SOCIAL_SENTIMENT_FLOOR = 0.0       # negative mean sentiment is a backlash


def _path(filename: str) -> Optional[str]:
    candidate = os.path.join(REPO_ROOT, filename)
    return candidate if os.path.exists(candidate) else None


@functools.lru_cache(maxsize=8)
def _load(filename: str) -> Optional[pd.DataFrame]:
    path = _path(filename)
    if not path:
        return None
    frame = pd.read_csv(path)
    if "timestamp" in frame.columns:
        frame["_hour"] = frame["timestamp"].astype(str).str.slice(0, 13)
    return frame


def _scoped(frame: Optional[pd.DataFrame], user: Dict[str, Any]) -> Optional[pd.DataFrame]:
    """Restrict a channel frame to the campaigns this user owns.

    Admins get everything. This runs before any statistic is computed, so a
    marketer's totals are their own -- not a filtered view of someone else's.
    """
    if frame is None:
        return None
    campaigns = allowed_campaigns(user)
    if "campaign_id" not in frame.columns:
        return frame
    return frame[frame["campaign_id"].isin(campaigns)]


def _summary_stats(key: str, frame: pd.DataFrame) -> Dict[str, Any]:
    """A few headline numbers per channel, in that channel's own units."""
    stats: Dict[str, Any] = {"rows": int(len(frame))}
    if "timestamp" in frame:
        stats["window"] = {
            "from": str(frame["timestamp"].min()),
            "to": str(frame["timestamp"].max()),
        }
    if key == "paid":
        stats["headline"] = [
            {"label": "Total spend", "value": f"${frame['spend'].sum():,.0f}"},
            {"label": "Conversions", "value": f"{int(frame['conversions'].sum()):,}"},
            {"label": "Mean CPA", "value": f"${frame.loc[frame['cpa_$'] > 0, 'cpa_$'].mean():,.2f}"},
        ]
    elif key == "social":
        stats["headline"] = [
            {"label": "Impressions", "value": f"{int(frame['impressions'].sum()):,}"},
            {"label": "Mean sentiment", "value": f"{frame['sentiment_score'].mean():.2f}"},
            {"label": "Net followers", "value": f"{int(frame['follower_delta'].sum()):,}"},
        ]
    elif key == "crm":
        won = int((frame["stage"] == "won").sum())
        stats["headline"] = [
            {"label": "Leads", "value": f"{len(frame):,}"},
            {"label": "Won", "value": f"{won:,}"},
            {"label": "Mean churn risk", "value": f"{frame['churn_risk'].mean():.0%}"},
        ]
    elif key == "web":
        stats["headline"] = [
            {"label": "Sessions", "value": f"{int(frame['sessions'].sum()):,}"},
            {"label": "Checkouts", "value": f"{int(frame['checkout_completions'].sum()):,}"},
            {"label": "Mean 5xx rate", "value": f"{frame['http_5xx_rate'].mean():.2%}"},
        ]
    return stats


@router.get("/channels")
async def list_channels(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    """Catalog of the four silos plus the conformed model that unifies them."""
    catalog = channel_catalog()
    catalog["scope"] = {"campaigns": allowed_campaigns(user), "is_admin": user["role"] == "admin"}
    for channel in catalog["channels"]:
        frame = _scoped(_load(channel["file"]), user)
        channel["available"] = frame is not None
        channel["stats"] = _summary_stats(channel["key"], frame) if frame is not None else {"rows": 0}

    normalized = _scoped(_load(catalog["normalized"]["file"]), user)
    catalog["normalized"]["available"] = normalized is not None
    catalog["normalized"]["stats"] = (
        {
            "rows": int(len(normalized)),
            "by_channel": normalized["source_channel"].value_counts().to_dict(),
            # Null counts are the honest part: social/CRM/web carry no spend.
            "null_spend_rows": int(normalized["spend"].isna().sum()),
        }
        if normalized is not None
        else {"rows": 0}
    )
    return catalog


@router.get("/channels/{key}")
async def channel_detail(
    key: str, sample: int = 8, user: Dict[str, Any] = Depends(current_user)
) -> Dict[str, Any]:
    """Schema, live stats and a few real rows, for the dataset explainer."""
    if key not in CHANNELS:
        raise HTTPException(status_code=404, detail=f"Unknown channel '{key}'. Expected one of {CHANNEL_ORDER}.")

    channel = dict(CHANNELS[key])
    raw = _load(channel["file"])
    frame = _scoped(raw, user)
    if raw is None:
        raise HTTPException(
            status_code=404,
            detail=f"{channel['file']} not found. Run: python -m backend.database.generate_multichannel",
        )

    columns = [c for c in frame.columns if not c.startswith("_")]
    channel["stats"] = _summary_stats(key, frame)
    channel["sample_rows"] = frame[columns].head(max(1, min(sample, 50))).to_dict(orient="records")
    channel["columns"] = columns
    return channel


def _flag_paid(frame: pd.DataFrame) -> pd.DataFrame:
    median_clicks = frame.groupby("campaign_id")["clicks"].transform("median")
    dead_funnel = (frame["conversions"] == 0) & (frame["spend"] >= PAID_DEAD_FUNNEL_SPEND)
    bot = frame["clicks"] >= (median_clicks * PAID_BOT_CLICK_MULTIPLE)
    flagged = frame[dead_funnel | bot].copy()
    if flagged.empty:
        # .apply(axis=1) on an empty frame returns a DataFrame, not a Series,
        # so assigning _signal/_metric below would raise. A user with no
        # flagged rows is a normal outcome, not an error.
        return flagged.assign(_signal=pd.Series(dtype="object"), _metric=pd.Series(dtype="object"))
    flagged["_signal"] = [
        "Spend continuing against zero conversions" if d else "Click volume far above this campaign's baseline"
        for d in dead_funnel[dead_funnel | bot]
    ]
    flagged["_metric"] = flagged.apply(
        lambda r: f"${r['spend']:,.0f} spent, {int(r['conversions'])} conversions, {int(r['clicks']):,} clicks", axis=1
    )
    return flagged


def _flag_web(frame: pd.DataFrame) -> pd.DataFrame:
    mask = (frame["http_5xx_rate"] >= WEB_OUTAGE_5XX_RATE) | (frame["bounce_rate"] >= WEB_BOUNCE_CEILING)
    flagged = frame[mask].copy()
    if flagged.empty:
        # .apply(axis=1) on an empty frame returns a DataFrame, not a Series,
        # so assigning _signal/_metric below would raise. A user with no
        # flagged rows is a normal outcome, not an error.
        return flagged.assign(_signal=pd.Series(dtype="object"), _metric=pd.Series(dtype="object"))
    flagged["_signal"] = "Landing path failing or bouncing"
    flagged["_metric"] = flagged.apply(
        lambda r: f"{r['http_5xx_rate']:.0%} 5xx on {r['landing_path']}, {int(r['checkout_completions'])} checkouts", axis=1
    )
    return flagged


def _flag_crm(frame: pd.DataFrame) -> pd.DataFrame:
    mask = (frame["churn_risk"] >= CRM_CHURN_CEILING) & (frame["touches"] == 0)
    flagged = frame[mask].copy()
    if flagged.empty:
        # .apply(axis=1) on an empty frame returns a DataFrame, not a Series,
        # so assigning _signal/_metric below would raise. A user with no
        # flagged rows is a normal outcome, not an error.
        return flagged.assign(_signal=pd.Series(dtype="object"), _metric=pd.Series(dtype="object"))
    flagged["_signal"] = "Leads arriving but stalling untouched"
    flagged["_metric"] = flagged.apply(
        lambda r: f"stage '{r['stage']}', {r['churn_risk']:.0%} churn risk, {int(r['touches'])} touches", axis=1
    )
    return flagged


def _flag_social(frame: pd.DataFrame) -> pd.DataFrame:
    mask = frame["sentiment_score"] < SOCIAL_SENTIMENT_FLOOR
    flagged = frame[mask].copy()
    if flagged.empty:
        # .apply(axis=1) on an empty frame returns a DataFrame, not a Series,
        # so assigning _signal/_metric below would raise. A user with no
        # flagged rows is a normal outcome, not an error.
        return flagged.assign(_signal=pd.Series(dtype="object"), _metric=pd.Series(dtype="object"))
    flagged["_signal"] = "Negative sentiment and follower loss"
    flagged["_metric"] = flagged.apply(
        lambda r: f"sentiment {r['sentiment_score']:.2f}, {int(r['follower_delta']):,} followers, {int(r['comments']):,} comments", axis=1
    )
    return flagged


_FLAGGERS = {"paid": _flag_paid, "web": _flag_web, "crm": _flag_crm, "social": _flag_social}


@router.get("/cross_channel_incidents")
async def cross_channel_incidents(
    min_channels: int = 2, user: Dict[str, Any] = Depends(current_user)
) -> Dict[str, Any]:
    """Windows where two or more silos went wrong on the same campaign at once.

    This is detected from the data, not scripted into the response: each channel
    is flagged in its own vocabulary, then correlated on (campaign_id, hour).
    """
    per_channel: Dict[str, pd.DataFrame] = {}
    for key in CHANNEL_ORDER:
        frame = _scoped(_load(CHANNELS[key]["file"]), user)
        if frame is None:
            continue
        flagged = _FLAGGERS[key](frame)
        if not flagged.empty:
            per_channel[key] = flagged

    if not per_channel:
        return {
            "incidents": [],
            "note": "No channel data found. Run: python -m backend.database.generate_multichannel",
        }

    # Correlate on campaign + hour.
    buckets: Dict[tuple, Dict[str, Any]] = {}
    for key, flagged in per_channel.items():
        for _, row in flagged.iterrows():
            bucket = (str(row["campaign_id"]), str(row["_hour"]))
            entry = buckets.setdefault(bucket, {"evidence": {}})
            if key not in entry["evidence"]:
                entry["evidence"][key] = {
                    "channel": key,
                    "label": CHANNELS[key]["label"],
                    "icon": CHANNELS[key]["icon"],
                    "signal": row["_signal"],
                    "metric": row["_metric"],
                }

    correlated = [
        {
            "campaign_id": campaign,
            "window": f"{hour}:00",
            "channel_count": len(entry["evidence"]),
            "channels": sorted(entry["evidence"]),
            "evidence": [entry["evidence"][k] for k in CHANNEL_ORDER if k in entry["evidence"]],
        }
        for (campaign, hour), entry in buckets.items()
        if len(entry["evidence"]) >= max(1, min_channels)
    ]
    correlated.sort(key=lambda i: (-i["channel_count"], i["window"]))

    single = sum(1 for e in buckets.values() if len(e["evidence"]) == 1)
    return {
        "incidents": correlated[:60],
        "total_correlated": len(correlated),
        "single_channel_alerts": single,
        "explanation": (
            f"{len(correlated)} windows show {min_channels}+ silos failing together on the same "
            f"campaign. A further {single} windows look anomalous in only one silo -- those are the "
            f"alerts a single-channel tool would fire without a root cause."
        ),
    }


@router.get("/forecast_anomalies")
async def forecast_anomalies(
    metric: str = "cvr",
    confidence: float = 0.99,
    backend: Optional[str] = None,
    limit: int = 40,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    """Time-series anomaly detection over paid media.

    Runs BigQuery ML ARIMA_PLUS when GCP credentials are configured, and an
    equivalent local forecast otherwise. The response always names the backend
    that produced it, so a demo never implies BigQuery ran when it did not.

    Scoped: a marketer only sees forecasts for their own campaigns.
    """
    from backend.ml_models import forecast_detector as fd

    frame = _scoped(_load(CHANNELS["paid"]["file"]), user)
    if frame is None:
        return {
            "anomalies": [],
            "note": "channel_paid.csv not found. Run: python -m backend.database.generate_multichannel",
        }

    try:
        series = fd.build_series_from_frame(frame, metric=metric)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    result = fd.detect_timeseries_anomalies(
        series, metric=metric, confidence=confidence, requested_backend=backend
    )
    result["available_metrics"] = fd.available_metrics()
    result["scope_campaigns"] = allowed_campaigns(user)
    result["total_anomalies"] = len(result["anomalies"])
    result["anomalies"] = result["anomalies"][: max(1, min(limit, 200))]
    return result

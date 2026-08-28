"""Synthesise the four-silo dataset AnomAI unifies.

Run:
    python -m backend.database.generate_multichannel

Writes channel_paid.csv, channel_social.csv, channel_crm.csv, channel_web.csv
and normalized_metrics.csv to the repository root.

Two things make this more than four relabelled copies of one table:

1. The schemas are genuinely different. Social has no spend. CRM has no clicks.
   Web has no money at all. A conformer maps them onto a shared model, and where
   a channel truly lacks a measure the conformed field is null rather than
   invented.

2. Incidents are CORRELATED ACROSS CHANNELS on the same campaign_id and hour.
   A checkout outage shows as a 5xx spike in web, zero conversions against
   continuing spend in paid, and leads stalling in CRM. Detecting that in one
   silo is anomaly detection; seeing it as one incident across four is the
   product.

Everything is seeded, so the dataset is byte-reproducible.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta

import numpy as np
import pandas as pd

from backend.database.channels import CHANNELS

SEED = 20260828
HOURS = 240
CAMPAIGNS = [f"CMP_{i:04d}" for i in range(1, 11)]
START = datetime(2026, 8, 18, 0, 0, 0)

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))

DEVICES = ["mobile", "desktop", "tablet"]
PLACEMENTS = ["feed", "search", "display", "video"]
PLATFORMS = ["instagram", "tiktok", "linkedin", "x"]
USE_CASES = ["Retargeting", "Prospecting", "Brand_Awareness", "Performance_Search"]
STAGES = ["new", "mql", "sql", "opportunity", "won", "lost"]
OWNERS = ["a.rao", "j.mehta", "s.patel", "l.chen", "d.okafor"]
PATHS = ["/", "/checkout", "/pricing", "/product/air-max", "/cart"]
REFERRERS = ["organic", "paid", "social", "direct", "email"]

# --- Scripted cross-channel incidents --------------------------------------
# Each spans a contiguous hour range on one campaign and shows up in several
# channels at once. These are the demo's story beats.
INCIDENTS = [
    {
        "key": "CHECKOUT_5XX",
        "campaign": "CMP_0002",
        "start_hour": 96,
        "duration": 6,
        "label": "Checkout gateway 5xx outage",
        "channels": ["web", "paid", "crm"],
    },
    {
        "key": "BOT_FLOOD",
        "campaign": "CMP_0005",
        "start_hour": 140,
        "duration": 4,
        "label": "Bot-farm click flood",
        "channels": ["paid", "web"],
    },
    {
        # CMP_0004, not CMP_0007: social only covers the first six campaigns, so
        # an incident aimed outside that range writes silently to nothing.
        "key": "SENTIMENT_BACKLASH",
        "campaign": "CMP_0004",
        "start_hour": 180,
        "duration": 8,
        "label": "Creative backlash on social",
        "channels": ["social", "paid"],
    },
]

# Which campaigns each channel actually emits. An incident targeting a campaign
# a channel never writes would produce no rows at all, silently.
CHANNEL_CAMPAIGN_COUNT = {"paid": 10, "social": 6, "crm": 8, "web": len(PATHS)}


def _validate_incidents() -> None:
    for inc in INCIDENTS:
        index = CAMPAIGNS.index(inc["campaign"])
        for channel in inc["channels"]:
            limit = CHANNEL_CAMPAIGN_COUNT[channel]
            if channel == "web":
                # web cycles campaigns by landing path, so it only ever emits
                # the first len(PATHS) campaigns.
                limit = len(PATHS)
            if index >= limit:
                raise ValueError(
                    f"Incident {inc['key']} targets {inc['campaign']} but channel "
                    f"'{channel}' only emits the first {limit} campaigns. It would "
                    f"generate no rows."
                )


def _incident_at(hour: int, campaign: str, channel: str):
    for inc in INCIDENTS:
        if (
            inc["campaign"] == campaign
            and channel in inc["channels"]
            and inc["start_hour"] <= hour < inc["start_hour"] + inc["duration"]
        ):
            return inc
    return None


def _ts(hour: int) -> str:
    return (START + timedelta(hours=hour)).strftime("%Y-%m-%d %H:%M:%S")


# --- Channel generators ----------------------------------------------------


def build_paid(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for hour in range(HOURS):
        for ci, campaign in enumerate(CAMPAIGNS):
            inc = _incident_at(hour, campaign, "paid")

            impressions = int(rng.normal(9000 + ci * 400, 1200))
            impressions = max(impressions, 500)
            ctr = rng.normal(0.021, 0.004)
            clicks = max(int(impressions * max(ctr, 0.002)), 1)
            cpc = max(rng.normal(1.35, 0.25), 0.15)
            spend = round(clicks * cpc, 2)
            cvr = max(rng.normal(0.031, 0.008), 0.001)
            conversions = int(clicks * cvr)
            bounce = float(np.clip(rng.normal(0.42, 0.07), 0.05, 0.98))

            if inc and inc["key"] == "CHECKOUT_5XX":
                # Spend keeps flowing; the funnel is dead behind it.
                conversions = 0
                bounce = float(np.clip(rng.normal(0.94, 0.02), 0.7, 0.99))
                spend = round(spend * 1.15, 2)
            elif inc and inc["key"] == "BOT_FLOOD":
                clicks = int(clicks * rng.uniform(9, 14))
                spend = round(spend * 0.35, 2)   # cheap junk inventory
                conversions = max(int(conversions * 0.05), 0)
                bounce = float(np.clip(rng.normal(0.97, 0.01), 0.8, 0.999))
            elif inc and inc["key"] == "SENTIMENT_BACKLASH":
                conversions = max(int(conversions * 0.35), 0)
                spend = round(spend * 1.05, 2)

            revenue = round(conversions * max(rng.normal(78, 14), 12), 2)
            cpa = round(spend / conversions, 2) if conversions else 0.0

            rows.append({
                "record_id": f"PAID_{hour:04d}_{ci:02d}",
                "timestamp": _ts(hour),
                "campaign_id": campaign,
                "use_case": USE_CASES[ci % len(USE_CASES)],
                "device": DEVICES[int(rng.integers(0, len(DEVICES)))],
                "placement": PLACEMENTS[ci % len(PLACEMENTS)],
                "impressions": impressions,
                "clicks": clicks,
                "spend": spend,
                "conversions": conversions,
                "cpa_$": cpa,
                "revenue": revenue,
                "bounce_rate": round(bounce, 3),
            })
    return pd.DataFrame(rows)


def build_social(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for hour in range(0, HOURS, 2):
        for ci, campaign in enumerate(CAMPAIGNS[:6]):
            inc = _incident_at(hour, campaign, "social")

            impressions = max(int(rng.normal(15000 + ci * 900, 2600)), 400)
            eng_rate = rng.normal(0.038, 0.009)
            engagements = max(int(impressions * max(eng_rate, 0.002)), 1)
            reactions = int(engagements * rng.uniform(0.55, 0.75))
            shares = int(engagements * rng.uniform(0.05, 0.14))
            comments = max(engagements - reactions - shares, 0)
            follower_delta = int(rng.normal(120, 45))
            sentiment = float(np.clip(rng.normal(0.34, 0.16), -1, 1))
            vcr = float(np.clip(rng.normal(0.46, 0.11), 0.02, 0.99))

            if inc and inc["key"] == "SENTIMENT_BACKLASH":
                comments = int(comments * rng.uniform(6, 11))
                engagements = reactions + shares + comments
                sentiment = float(np.clip(rng.normal(-0.62, 0.12), -1, 0))
                follower_delta = int(rng.normal(-980, 260))
                vcr = float(np.clip(vcr * 0.45, 0.01, 0.99))

            rows.append({
                "record_id": f"SOC_{hour:04d}_{ci:02d}",
                "timestamp": _ts(hour),
                "post_id": f"POST_{ci:02d}_{hour // 2:04d}",
                "campaign_id": campaign,
                "platform": PLATFORMS[ci % len(PLATFORMS)],
                "impressions": impressions,
                "engagements": engagements,
                "reactions": reactions,
                "shares": shares,
                "comments": comments,
                "follower_delta": follower_delta,
                "sentiment_score": round(sentiment, 3),
                "video_completion_rate": round(vcr, 3),
            })
    return pd.DataFrame(rows)


def build_crm(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    lead_no = 0
    for hour in range(0, HOURS, 3):
        for ci, campaign in enumerate(CAMPAIGNS[:8]):
            inc = _incident_at(hour, campaign, "crm")
            for _ in range(int(rng.integers(1, 4))):
                lead_no += 1
                stage_idx = int(np.clip(rng.normal(2.0, 1.3), 0, len(STAGES) - 1))
                stage = STAGES[stage_idx]
                lifecycle = max(int(rng.normal(11, 6)), 0)
                touches = max(int(rng.normal(4, 2)), 0)
                mql = int(np.clip(rng.normal(62, 18), 0, 100))
                deal = round(max(rng.normal(4200, 1500), 200), 2)
                churn = float(np.clip(rng.normal(0.24, 0.11), 0, 1))

                if inc and inc["key"] == "CHECKOUT_5XX":
                    # Leads arrive but cannot transact, so they stall and rot.
                    stage = "new"
                    lifecycle = max(int(rng.normal(29, 5)), 14)
                    touches = 0
                    churn = float(np.clip(rng.normal(0.86, 0.07), 0, 1))
                    deal = round(deal * 0.4, 2)

                rows.append({
                    "record_id": f"CRM_{lead_no:06d}",
                    "timestamp": _ts(hour),
                    "lead_id": f"LEAD_{lead_no:06d}",
                    "campaign_id": campaign,
                    "source_channel": REFERRERS[int(rng.integers(0, len(REFERRERS)))],
                    "stage": stage,
                    "lifecycle_days": lifecycle,
                    "touches": touches,
                    "mql_score": mql,
                    "deal_value": deal,
                    "churn_risk": round(churn, 3),
                    "owner": OWNERS[lead_no % len(OWNERS)],
                })
    return pd.DataFrame(rows)


def build_web(rng: np.random.Generator) -> pd.DataFrame:
    rows = []
    for hour in range(HOURS):
        for pi, path in enumerate(PATHS):
            campaign = CAMPAIGNS[pi % len(CAMPAIGNS)]
            inc = _incident_at(hour, campaign, "web")

            sessions = max(int(rng.normal(2100 - pi * 180, 320)), 40)
            pageviews = int(sessions * max(rng.normal(3.1, 0.6), 1.0))
            avg_sec = float(max(rng.normal(148, 32), 8))
            bounce = float(np.clip(rng.normal(0.39, 0.08), 0.03, 0.99))
            err = float(np.clip(rng.normal(0.004, 0.002), 0, 1))
            starts = int(sessions * max(rng.normal(0.19, 0.04), 0.01))
            completions = int(starts * max(rng.normal(0.61, 0.09), 0.0))

            if inc and inc["key"] == "CHECKOUT_5XX":
                err = float(np.clip(rng.normal(0.93, 0.03), 0, 1))
                completions = 0
                bounce = float(np.clip(rng.normal(0.91, 0.03), 0.5, 0.99))
                avg_sec = float(max(rng.normal(24, 6), 4))
            elif inc and inc["key"] == "BOT_FLOOD":
                sessions = int(sessions * rng.uniform(7, 11))
                pageviews = int(sessions * 1.02)      # one page, then gone
                avg_sec = float(max(rng.normal(3.2, 1.1), 0.5))
                bounce = float(np.clip(rng.normal(0.985, 0.008), 0.8, 0.999))
                starts = 0
                completions = 0

            rows.append({
                "record_id": f"WEB_{hour:04d}_{pi:02d}",
                "timestamp": _ts(hour),
                "session_id": f"SESS_{hour:04d}_{pi:02d}",
                "campaign_id": campaign,
                "landing_path": path,
                "referrer": REFERRERS[pi % len(REFERRERS)],
                "device": DEVICES[pi % len(DEVICES)],
                "sessions": sessions,
                "pageviews": pageviews,
                "avg_session_sec": round(avg_sec, 1),
                "bounce_rate": round(bounce, 3),
                "http_5xx_rate": round(err, 4),
                "checkout_starts": starts,
                "checkout_completions": completions,
            })
    return pd.DataFrame(rows)


# --- Conformer -------------------------------------------------------------


def conform(paid, social, crm, web) -> pd.DataFrame:
    """Map four different shapes onto one model.

    Where a channel genuinely lacks a measure the field stays null. That is the
    honest thing to do and it is visible in the UI.
    """
    frames = []

    frames.append(pd.DataFrame({
        "window_start": paid["timestamp"],
        "source_channel": "paid",
        "campaign_id": paid["campaign_id"],
        "entity_id": paid["record_id"],
        "reach": paid["impressions"],
        "interactions": paid["clicks"],
        "conversions": paid["conversions"],
        "spend": paid["spend"],
        "value": paid["revenue"],
        # Inverse bounce: a healthy click-through is a quality signal.
        "quality_score": (1.0 - paid["bounce_rate"]).round(3),
        "failure_rate": paid["bounce_rate"],
    }))

    frames.append(pd.DataFrame({
        "window_start": social["timestamp"],
        "source_channel": "social",
        "campaign_id": social["campaign_id"],
        "entity_id": social["post_id"],
        "reach": social["impressions"],
        "interactions": social["engagements"],
        "conversions": pd.NA,          # social does not convert directly
        "spend": pd.NA,                # organic: no money out
        "value": pd.NA,
        # Sentiment runs -1..1; rescale to 0..1 without inventing precision.
        "quality_score": ((social["sentiment_score"] + 1) / 2).round(3),
        "failure_rate": (1.0 - social["video_completion_rate"]).round(3),
    }))

    crm_won = (crm["stage"] == "won").astype(int)
    frames.append(pd.DataFrame({
        "window_start": crm["timestamp"],
        "source_channel": "crm",
        "campaign_id": crm["campaign_id"],
        "entity_id": crm["lead_id"],
        "reach": 1,                    # one lead is one unit of reach
        "interactions": crm["touches"],
        "conversions": crm_won,
        "spend": pd.NA,
        "value": crm["deal_value"].where(crm_won == 1, pd.NA),
        "quality_score": (crm["mql_score"] / 100).round(3),
        "failure_rate": crm["churn_risk"],
    }))

    frames.append(pd.DataFrame({
        "window_start": web["timestamp"],
        "source_channel": "web",
        "campaign_id": web["campaign_id"],
        "entity_id": web["session_id"],
        "reach": web["sessions"],
        "interactions": web["pageviews"],
        "conversions": web["checkout_completions"],
        "spend": pd.NA,
        "value": pd.NA,
        "quality_score": (1.0 - web["bounce_rate"]).round(3),
        "failure_rate": web["http_5xx_rate"],
    }))

    out = pd.concat(frames, ignore_index=True)
    return out.sort_values(["window_start", "source_channel", "campaign_id"]).reset_index(drop=True)


def main() -> None:
    _validate_incidents()
    rng = np.random.default_rng(SEED)

    paid = build_paid(rng)
    social = build_social(rng)
    crm = build_crm(rng)
    web = build_web(rng)
    normalized = conform(paid, social, crm, web)

    targets = [
        (CHANNELS["paid"]["file"], paid),
        (CHANNELS["social"]["file"], social),
        (CHANNELS["crm"]["file"], crm),
        (CHANNELS["web"]["file"], web),
        ("normalized_metrics.csv", normalized),
    ]

    for filename, frame in targets:
        path = os.path.join(REPO_ROOT, filename)
        frame.to_csv(path, index=False)
        print(f"{filename:26s} {len(frame):>7,} rows  {len(frame.columns):>2} cols")

    print()
    print("Correlated incidents written:")
    for inc in INCIDENTS:
        span = f"h{inc['start_hour']}-{inc['start_hour'] + inc['duration']}"
        print(f"  {inc['label']:34s} {inc['campaign']}  {span:12s} -> {', '.join(inc['channels'])}")


if __name__ == "__main__":
    main()

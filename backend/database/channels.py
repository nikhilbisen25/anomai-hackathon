"""Channel definitions: the four silos AnomAI unifies, and what each one holds.

This module is the single source of truth for the cross-channel data model. It
is consumed by three things:

  * generate_multichannel.py, which synthesises data matching these schemas
  * GET /api/channels, which powers the dataset explainers in the UI
  * the conformer, which maps four different shapes onto one metric model

The point of the product is that these four schemas are genuinely DIFFERENT.
Social has no spend and no CPA. CRM has no clicks or impressions. Web has no
spend. Reconciling them is the actual work; four relabelled copies of one
ad-campaign row would not be a cross-channel product.
"""

import copy
from typing import Any, Dict, List

# --- Field-level documentation --------------------------------------------
# Each entry: (name, type, description, unit)


def _f(name: str, type_: str, description: str, unit: str = "") -> Dict[str, str]:
    return {"name": name, "type": type_, "description": description, "unit": unit}


PAID_FIELDS: List[Dict[str, str]] = [
    _f("record_id", "string", "Unique row identifier for this ad-serving event."),
    _f("timestamp", "datetime", "When the ad-serving window closed."),
    _f("campaign_id", "string", "Advertiser campaign this spend belongs to."),
    _f("use_case", "string", "Campaign objective, e.g. Retargeting or Prospecting."),
    _f("device", "string", "Device class the impression was served to."),
    _f("placement", "string", "Where the ad ran: feed, search, display or video."),
    _f("impressions", "integer", "Times the ad was rendered.", "count"),
    _f("clicks", "integer", "Times the ad was clicked.", "count"),
    _f("spend", "float", "Money spent in this window.", "USD"),
    _f("conversions", "integer", "Attributed conversions.", "count"),
    _f("cpa_$", "float", "Cost per acquisition: spend divided by conversions.", "USD"),
    _f("revenue", "float", "Revenue attributed to this spend.", "USD"),
    _f("bounce_rate", "float", "Share of click-throughs that bounced.", "0-1"),
]

SOCIAL_FIELDS: List[Dict[str, str]] = [
    _f("record_id", "string", "Unique row identifier for this post-performance snapshot."),
    _f("timestamp", "datetime", "When the snapshot was taken."),
    _f("post_id", "string", "Organic post identifier."),
    _f("campaign_id", "string", "Campaign the post supports, when it is part of one."),
    _f("platform", "string", "Network: instagram, tiktok, linkedin or x."),
    _f("impressions", "integer", "Times the post was shown.", "count"),
    _f("engagements", "integer", "Any interaction: reaction, comment, share or save.", "count"),
    _f("reactions", "integer", "Likes and equivalents.", "count"),
    _f("shares", "integer", "Reposts and shares.", "count"),
    _f("comments", "integer", "Comments received.", "count"),
    _f("follower_delta", "integer", "Net followers gained or lost in the window.", "count"),
    _f("sentiment_score", "float", "Mean comment sentiment. Negative means backlash.", "-1 to 1"),
    _f("video_completion_rate", "float", "Share of video views watched to the end.", "0-1"),
]

CRM_FIELDS: List[Dict[str, str]] = [
    _f("record_id", "string", "Unique row identifier for this lead snapshot."),
    _f("timestamp", "datetime", "When the lead last changed state."),
    _f("lead_id", "string", "CRM lead identifier."),
    _f("campaign_id", "string", "Campaign credited with sourcing the lead."),
    _f("source_channel", "string", "Where the lead came from: paid, social, web or referral."),
    _f("stage", "string", "Pipeline stage: new, mql, sql, opportunity, won or lost."),
    _f("lifecycle_days", "integer", "Days since the lead entered the pipeline.", "days"),
    _f("touches", "integer", "Sales touches recorded against the lead.", "count"),
    _f("mql_score", "integer", "Marketing-qualified lead score.", "0-100"),
    _f("deal_value", "float", "Deal size, actual if won and forecast otherwise.", "USD"),
    _f("churn_risk", "float", "Modelled probability the lead goes cold.", "0-1"),
    _f("owner", "string", "Sales rep who owns the lead."),
]

WEB_FIELDS: List[Dict[str, str]] = [
    _f("record_id", "string", "Unique row identifier for this session-analytics bucket."),
    _f("timestamp", "datetime", "Start of the analytics bucket."),
    _f("session_id", "string", "Analytics session bucket identifier."),
    _f("campaign_id", "string", "Campaign from the inbound UTM, when present."),
    _f("landing_path", "string", "First page of the session."),
    _f("referrer", "string", "Traffic source: organic, paid, social, direct or email."),
    _f("device", "string", "Device class the session ran on: mobile, desktop or tablet."),
    _f("sessions", "integer", "Sessions in this bucket.", "count"),
    _f("pageviews", "integer", "Pages viewed across those sessions.", "count"),
    _f("avg_session_sec", "float", "Mean session duration.", "seconds"),
    _f("bounce_rate", "float", "Share of single-page sessions.", "0-1"),
    _f("http_5xx_rate", "float", "Share of requests that returned a 5xx.", "0-1"),
    _f("checkout_starts", "integer", "Sessions that began checkout.", "count"),
    _f("checkout_completions", "integer", "Sessions that completed checkout.", "count"),
]


CHANNELS: Dict[str, Dict[str, Any]] = {
    "paid": {
        "key": "paid",
        "label": "Paid Media",
        "icon": "💳",
        "file": "channel_paid.csv",
        "system_of_record": "Ad platform reporting API",
        "grain": "One row per campaign per hour",
        "summary": (
            "What you spent and what it bought. The only channel that carries money "
            "out, so it is where budget drain shows up first."
        ),
        "why_it_matters": (
            "Spend is the fastest-moving number in the business. An outage downstream "
            "does not stop it, which is exactly how budget gets burned against a dead funnel."
        ),
        "detects": [
            "Budget drain against zero conversions",
            "Click fraud and bot-farm traffic",
            "Cost-per-acquisition escalation",
        ],
        "fields": PAID_FIELDS,
    },
    "social": {
        "key": "social",
        "label": "Social / Organic",
        "icon": "📣",
        "file": "channel_social.csv",
        "system_of_record": "Social platform insights API",
        "grain": "One row per post per hour",
        "summary": (
            "Reach and reaction on owned posts. Has impressions like paid media, but "
            "no spend and no CPA -- engagement and sentiment are the currency."
        ),
        "why_it_matters": (
            "Sentiment turns before revenue does. A backlash shows here hours before "
            "it reaches the conversion rate in paid."
        ),
        "detects": [
            "Sentiment collapse and comment backlash",
            "Engagement farming and inauthentic amplification",
            "Follower loss events",
        ],
        "fields": SOCIAL_FIELDS,
    },
    "crm": {
        "key": "crm",
        "label": "CRM Pipeline",
        "icon": "🧭",
        "file": "channel_crm.csv",
        "system_of_record": "CRM (Salesforce / HubSpot equivalent)",
        "grain": "One row per lead state change",
        "summary": (
            "What happened to the humans after the click. No impressions, no clicks, "
            "no spend -- stages, deal value and time."
        ),
        "why_it_matters": (
            "Paid media can report a conversion that the pipeline never sees. "
            "Reconciling the two is how you find attribution that is lying to you."
        ),
        "detects": [
            "Leads stalling in a pipeline stage",
            "Conversions in paid with no matching CRM lead",
            "Deal-value collapse against forecast",
        ],
        "fields": CRM_FIELDS,
    },
    "web": {
        "key": "web",
        "label": "Web Analytics",
        "icon": "🌐",
        "file": "channel_web.csv",
        "system_of_record": "Web analytics / RUM",
        "grain": "One row per landing path per hour",
        "summary": (
            "What the site did when the traffic arrived. Sessions and errors, no spend. "
            "This is the channel that explains WHY the other three moved."
        ),
        "why_it_matters": (
            "A 5xx spike here is the root cause behind a paid-media budget drain. "
            "Without this channel the engine can detect the drain but not explain it."
        ),
        "detects": [
            "HTTP 5xx outages on a landing path",
            "Checkout funnel abandonment",
            "Bounce-rate spikes after a deploy",
        ],
        "fields": WEB_FIELDS,
    },
}

CHANNEL_ORDER = ["paid", "social", "crm", "web"]

# --- The conformed model ---------------------------------------------------
# What all four channels are mapped onto. Fields that a channel genuinely does
# not have stay null rather than being invented -- that honesty is the point.

NORMALIZED_FIELDS: List[Dict[str, str]] = [
    _f("window_start", "datetime", "Start of the aggregation window."),
    _f("source_channel", "string", "Which silo the row came from."),
    _f("campaign_id", "string", "Join key across all four channels."),
    _f("entity_id", "string", "Native identifier in the source system."),
    _f("reach", "integer", "Impressions for paid and social, sessions for web, leads for CRM.", "count"),
    _f("interactions", "integer", "Clicks, engagements, pageviews or sales touches.", "count"),
    _f("conversions", "integer", "Conversions, won deals or completed checkouts.", "count"),
    _f("spend", "float", "Money out. Null for social, CRM and web.", "USD"),
    _f("value", "float", "Money in: revenue or deal value. Null where unknown.", "USD"),
    _f("quality_score", "float", "Channel-native health signal, normalised to 0-1.", "0-1"),
    _f("failure_rate", "float", "Bounce rate, 5xx rate or churn risk, whichever the channel has.", "0-1"),
]

NORMALIZED_DOC = {
    "label": "Conformed Cross-Channel Model",
    "icon": "🧩",
    "file": "normalized_metrics.csv",
    "summary": (
        "All four silos mapped onto one row shape so they can be queried together. "
        "This table is the product: it is what replaces the spreadsheet reconciliation."
    ),
    "why_it_matters": (
        "Each channel measures something different, so a shared model has to pick "
        "concepts that survive translation -- reach, interactions, conversions, money "
        "in, money out, and a health signal. Where a channel genuinely lacks a "
        "measure the field is null, never guessed."
    ),
    "mapping": {
        "paid": "impressions -> reach, clicks -> interactions, spend -> spend, revenue -> value, bounce_rate -> failure_rate",
        "social": "impressions -> reach, engagements -> interactions, spend is null, sentiment -> quality_score",
        "crm": "1 lead -> reach, touches -> interactions, won deals -> conversions, deal_value -> value, churn_risk -> failure_rate",
        "web": "sessions -> reach, pageviews -> interactions, checkout_completions -> conversions, http_5xx_rate -> failure_rate",
    },
    "fields": NORMALIZED_FIELDS,
}


def channel_catalog() -> Dict[str, Any]:
    """Everything the UI needs to explain the dataset, in one payload.

    Returns a DEEP COPY. Callers annotate the result per request -- per-user row
    counts, scoped stats -- and returning the module-level dicts by reference
    meant one request's numbers were written into shared state and served to the
    next caller. With tenant scoping that is a cross-tenant data leak: an admin's
    response showed whichever marketer had most recently been served.
    """
    return copy.deepcopy({
        "channels": [CHANNELS[k] for k in CHANNEL_ORDER],
        "normalized": NORMALIZED_DOC,
    })

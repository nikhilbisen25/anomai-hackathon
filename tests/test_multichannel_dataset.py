"""Tests for the four-silo dataset and the cross-channel correlation engine.

The claim under test is the product thesis: four genuinely different schemas,
conformed onto one model without inventing data, with incidents that show up in
several silos at once.
"""

import asyncio

import pandas as pd
import pytest

from backend.database import channels as ch
from backend.database import generate_multichannel as gen
from backend.auth import USERS
from backend.routers import channels as api

# These endpoints now require an authenticated user. Run them as the admin so
# they test the detector rather than the scoping (see tests/test_auth_rbac.py
# for the per-tenant scoping tests).
ADMIN = USERS["admin@anomai.io"]


# --- The schemas must actually differ --------------------------------------


def test_four_channels_are_defined():
    assert ch.CHANNEL_ORDER == ["paid", "social", "crm", "web"]
    assert set(ch.CHANNELS) == set(ch.CHANNEL_ORDER)


def test_schemas_are_genuinely_different_not_relabelled():
    """Four copies of one ad-campaign row would not be a cross-channel product."""
    field_sets = {
        key: {f["name"] for f in ch.CHANNELS[key]["fields"]} for key in ch.CHANNEL_ORDER
    }
    for a in ch.CHANNEL_ORDER:
        for b in ch.CHANNEL_ORDER:
            if a >= b:
                continue
            assert field_sets[a] != field_sets[b], f"{a} and {b} have identical schemas"


@pytest.mark.parametrize(
    "channel,absent",
    [
        ("social", "spend"),   # organic posts cost no media money
        ("social", "cpa_$"),
        ("crm", "clicks"),     # CRM never sees a click
        ("crm", "impressions"),
        ("web", "spend"),      # analytics carries no money
    ],
)
def test_channel_genuinely_lacks_the_field(channel, absent):
    names = {f["name"] for f in ch.CHANNELS[channel]["fields"]}
    assert absent not in names, f"{channel} should not carry {absent}"


def test_every_field_is_documented():
    """The dataset explainers render these, so blanks would show in the UI."""
    for key in ch.CHANNEL_ORDER:
        for field in ch.CHANNELS[key]["fields"]:
            assert field["name"] and field["type"], f"{key}: malformed field {field}"
            assert len(field["description"]) > 15, f"{key}.{field['name']} has no real description"


# --- Generation ------------------------------------------------------------


@pytest.fixture(scope="module")
def frames():
    rng_a = __import__("numpy").random.default_rng(gen.SEED)
    paid = gen.build_paid(rng_a)
    social = gen.build_social(rng_a)
    crm = gen.build_crm(rng_a)
    web = gen.build_web(rng_a)
    return paid, social, crm, web


def test_generation_is_deterministic():
    """Same seed, same bytes -- a demo must reproduce."""
    import numpy as np

    a = gen.build_paid(np.random.default_rng(gen.SEED))
    b = gen.build_paid(np.random.default_rng(gen.SEED))
    pd.testing.assert_frame_equal(a, b)


def test_incident_targets_are_validated():
    """Regression: an incident aimed at a campaign a channel never emits wrote
    silently to nothing, and the social backlash produced zero rows."""
    gen._validate_incidents()  # must not raise for the shipped config

    original = gen.INCIDENTS[:]
    try:
        gen.INCIDENTS.append({
            "key": "IMPOSSIBLE",
            "campaign": gen.CAMPAIGNS[-1],   # only paid emits the last campaign
            "start_hour": 0,
            "duration": 1,
            "label": "unreachable",
            "channels": ["social"],
        })
        with pytest.raises(ValueError, match="would generate no rows|only emits"):
            gen._validate_incidents()
    finally:
        gen.INCIDENTS[:] = original


def test_checkout_outage_appears_in_three_silos_at_once(frames):
    paid, social, crm, web = frames
    inc = next(i for i in gen.INCIDENTS if i["key"] == "CHECKOUT_5XX")
    campaign = inc["campaign"]
    hours = [gen._ts(h)[:13] for h in range(inc["start_hour"], inc["start_hour"] + inc["duration"])]

    p = paid[(paid.campaign_id == campaign) & (paid.timestamp.str.slice(0, 13).isin(hours))]
    w = web[(web.campaign_id == campaign) & (web.timestamp.str.slice(0, 13).isin(hours))]
    c = crm[(crm.campaign_id == campaign) & (crm.timestamp.str.slice(0, 13).isin(hours))]

    assert len(p) > 0 and len(w) > 0, "incident produced no rows"
    # Money keeps going out while the funnel behind it is dead.
    assert p.spend.sum() > 0
    assert p.conversions.sum() == 0
    assert w.http_5xx_rate.mean() > 0.5
    assert w.checkout_completions.sum() == 0
    if len(c):
        assert (c.stage == "new").all()
        assert c.touches.sum() == 0


def test_bot_flood_inflates_clicks_far_above_baseline(frames):
    paid = frames[0]
    inc = next(i for i in gen.INCIDENTS if i["key"] == "BOT_FLOOD")
    campaign = inc["campaign"]
    hours = [gen._ts(h)[:13] for h in range(inc["start_hour"], inc["start_hour"] + inc["duration"])]

    subject = paid[paid.campaign_id == campaign]
    during = subject[subject.timestamp.str.slice(0, 13).isin(hours)]

    assert during.clicks.min() > subject.clicks.median() * 5
    assert during.bounce_rate.mean() > 0.9


def test_social_backlash_actually_lands(frames):
    """The bug this catches: the incident targeted a campaign social never emits."""
    social = frames[1]
    inc = next(i for i in gen.INCIDENTS if i["key"] == "SENTIMENT_BACKLASH")

    subject = social[social.campaign_id == inc["campaign"]]
    assert len(subject) > 0, "social emits no rows for the backlash campaign"

    negative = subject[subject.sentiment_score < 0]
    assert len(negative) > 0, "backlash produced no negative-sentiment rows"
    assert negative.follower_delta.sum() < 0


# --- Conformer -------------------------------------------------------------


def test_conformer_keeps_missing_measures_null_rather_than_inventing(frames):
    paid, social, crm, web = frames
    out = gen.conform(paid, social, crm, web)

    assert set(out.source_channel.unique()) == {"paid", "social", "crm", "web"}

    # Only paid carries money out. The others must be null, not zero: a zero
    # would read as "we spent nothing", which is a different claim.
    for channel in ["social", "crm", "web"]:
        assert out.loc[out.source_channel == channel, "spend"].isna().all(), (
            f"{channel} must not report a spend figure"
        )
    assert out.loc[out.source_channel == "paid", "spend"].notna().all()


def test_conformer_preserves_the_join_key(frames):
    out = gen.conform(*frames)
    assert out.campaign_id.notna().all()
    # The join key is what makes correlation possible at all.
    assert out.groupby("campaign_id")["source_channel"].nunique().max() >= 3


# --- Correlation engine ----------------------------------------------------


def test_cross_channel_detector_finds_a_multi_silo_incident():
    result = asyncio.run(api.cross_channel_incidents(min_channels=2, user=ADMIN))
    if result.get("note"):
        pytest.skip("channel CSVs not generated in this working tree")

    assert result["total_correlated"] > 0
    top = result["incidents"][0]
    assert top["channel_count"] >= 2
    assert len(top["evidence"]) == top["channel_count"]
    for ev in top["evidence"]:
        assert ev["signal"] and ev["metric"], "evidence must explain itself"


def test_three_silo_incident_is_ranked_above_two():
    result = asyncio.run(api.cross_channel_incidents(min_channels=2, user=ADMIN))
    if result.get("note"):
        pytest.skip("channel CSVs not generated in this working tree")
    counts = [i["channel_count"] for i in result["incidents"]]
    assert counts == sorted(counts, reverse=True), "worst incidents must sort first"


def test_single_channel_alerts_are_reported_separately():
    """The contrast is the pitch: correlated incidents vs lone noisy alerts."""
    result = asyncio.run(api.cross_channel_incidents(min_channels=2, user=ADMIN))
    if result.get("note"):
        pytest.skip("channel CSVs not generated in this working tree")
    assert result["single_channel_alerts"] >= 0
    assert str(result["total_correlated"]) in result["explanation"]


def test_unknown_channel_is_a_404():
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        asyncio.run(api.channel_detail("telepathy", user=ADMIN))
    assert exc.value.status_code == 404

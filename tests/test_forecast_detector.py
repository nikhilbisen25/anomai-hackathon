"""Time-series anomaly detection, and the two backends behind it.

The contract: one interface, two implementations. BigQuery ML ARIMA_PLUS in the
cloud, an equivalent local forecast when there are no credentials. Both return
the same row shape, and the caller is always told which one ran.
"""

import asyncio
import math
import statistics

import pandas as pd
import pytest

from backend.auth import USERS
from backend.database import generate_multichannel as gen
from backend.ml_models import forecast_detector as fd
from backend.routers import channels as api

ADMIN = USERS["admin@anomai.io"]

ML_DETECT_ANOMALIES_FIELDS = {
    "timestamp", "campaign_id", "metric", "actual", "forecast",
    "lower_bound", "upper_bound", "is_anomaly", "anomaly_probability",
}


@pytest.fixture(scope="module")
def paid():
    try:
        return pd.read_csv("channel_paid.csv")
    except FileNotFoundError:
        pytest.skip("channel_paid.csv not generated in this working tree")


def incident_hours(key):
    inc = next(i for i in gen.INCIDENTS if i["key"] == key)
    return inc["campaign"], {
        gen._ts(h)[:13] for h in range(inc["start_hour"], inc["start_hour"] + inc["duration"])
    }


def flagged_set(result):
    return {(a["campaign_id"], str(a["timestamp"])[:13]) for a in result["anomalies"]}


# --- Backend selection -----------------------------------------------------


def test_explicit_backend_choice_is_honoured(monkeypatch):
    monkeypatch.setenv("FORECAST_BACKEND", "local")
    assert fd.backend_name() == "local"
    monkeypatch.setenv("FORECAST_BACKEND", "bigquery")
    assert fd.backend_name() == "bigquery"


def test_auto_falls_back_to_local_without_credentials(monkeypatch):
    monkeypatch.setenv("FORECAST_BACKEND", "auto")
    monkeypatch.delenv("GCP_PROJECT", raising=False)
    monkeypatch.delenv("GOOGLE_CLOUD_PROJECT", raising=False)
    # google-cloud-bigquery is not installed here, so auto must resolve to local.
    assert fd.backend_name() == "local"


def test_bigquery_backend_reports_its_failure_rather_than_pretending(monkeypatch):
    """A broken cloud config must not look like a healthy local run."""
    monkeypatch.setenv("FORECAST_BACKEND", "bigquery")
    result = fd.detect_timeseries_anomalies({"CMP_X": []}, metric="cvr")
    assert result["backend"] == "local", "should have degraded to local"
    assert "bigquery_error" in result, "the reason must be surfaced, not swallowed"
    assert "local forecast ran instead" in result["note"]


def test_local_result_never_claims_to_be_bigquery():
    result = fd.detect_timeseries_anomalies({}, metric="cvr", requested_backend="local")
    assert result["backend"] == "local"
    assert "NOT BigQuery ML" in result["note"]


# --- Output contract -------------------------------------------------------


def test_rows_match_the_ml_detect_anomalies_shape(paid):
    series = fd.build_series_from_frame(paid, metric="cvr")
    scored = fd.detect_local(series["CMP_0002"])
    assert scored, "expected scored points"
    assert set(scored[0]) == ML_DETECT_ANOMALIES_FIELDS


def test_bounds_bracket_the_forecast(paid):
    series = fd.build_series_from_frame(paid, metric="cvr")
    for row in fd.detect_local(series["CMP_0001"])[:50]:
        assert row["lower_bound"] <= row["forecast"] <= row["upper_bound"]


def test_probability_is_a_probability(paid):
    series = fd.build_series_from_frame(paid, metric="cvr")
    for row in fd.detect_local(series["CMP_0001"]):
        assert 0.0 <= row["anomaly_probability"] <= 1.0


def test_flag_agrees_with_the_threshold(paid):
    series = fd.build_series_from_frame(paid, metric="cvr")
    for row in fd.detect_local(series["CMP_0002"], confidence=0.99):
        assert row["is_anomaly"] == (row["anomaly_probability"] >= 0.99)


# --- Detection quality -----------------------------------------------------


def test_checkout_outage_is_detected(paid):
    """The flagship incident: clicks keep arriving, conversions stop."""
    campaign, hours = incident_hours("CHECKOUT_5XX")
    series = fd.build_series_from_frame(paid, metric="cvr")
    result = fd.detect_timeseries_anomalies(series, metric="cvr", confidence=0.99)
    hits = sum(1 for h in hours if (campaign, h) in flagged_set(result))
    assert hits >= 4, f"only {hits}/{len(hours)} outage hours flagged"


def test_bot_flood_is_detected(paid):
    campaign, hours = incident_hours("BOT_FLOOD")
    series = fd.build_series_from_frame(paid, metric="clicks")
    result = fd.detect_timeseries_anomalies(series, metric="clicks", confidence=0.99)
    hits = sum(1 for h in hours if (campaign, h) in flagged_set(result))
    assert hits == len(hours), f"only {hits}/{len(hours)} bot-flood hours flagged"


def test_detector_is_not_simply_flagging_everything(paid):
    """A detector that flags 5% of everything has found nothing."""
    series = fd.build_series_from_frame(paid, metric="cvr")
    result = fd.detect_timeseries_anomalies(series, metric="cvr", confidence=0.99)
    total_points = sum(len(v) for v in series.values())
    rate = len(result["anomalies"]) / total_points
    assert rate < 0.04, f"flagged {rate:.1%} of all points; that is noise, not detection"


# --- Regressions for the two algorithmic fixes -----------------------------


def test_robust_spread_is_not_inflated_by_outliers():
    """Plain stdev let a six-hour outage widen the interval enough to hide itself."""
    clean = [0.0, 0.1, -0.1, 0.05, -0.05, 0.02, -0.02, 0.03, -0.03, 0.01]
    with_outliers = clean + [40.0, -40.0, 50.0]

    assert fd._robust_spread(with_outliers) < statistics.pstdev(with_outliers) / 5, (
        "MAD should barely move when extreme outliers are added"
    )
    assert fd._robust_spread(clean) == pytest.approx(fd._robust_spread(with_outliers), rel=0.6)


def test_robust_spread_handles_a_degenerate_series():
    """More than half identical residuals gives MAD 0; must not report no spread."""
    residuals = [0.0] * 10 + [5.0, -5.0]
    assert fd._robust_spread(residuals) > 0


def test_seasonal_baseline_uses_a_median_across_prior_seasons():
    """A single value from one season ago inherits that point's noise."""
    period = 4
    # Same slot across prior seasons: 10, 12, 11, then a contaminated 999.
    values = [10, 0, 0, 0, 12, 0, 0, 0, 11, 0, 0, 0, 999, 0, 0, 0, 0]
    baseline = fd._seasonal_baseline(values, 16, period)
    assert baseline == pytest.approx(11.5, abs=1.0), (
        f"expected a median near 11.5, got {baseline} -- a single prior season would give 999"
    )


# --- Derived metrics -------------------------------------------------------


def test_conversion_rate_is_available_and_preferred():
    assert fd.DEFAULT_METRIC == "cvr"
    assert "cvr" in fd.available_metrics()
    assert "roas" in fd.available_metrics()


def test_low_denominator_points_are_dropped_not_zeroed(paid):
    """A rate over 2 clicks is noise; it must not enter the series as 0.0."""
    frame = paid.copy()
    frame.loc[frame.index[:5], "clicks"] = 1
    series = fd.build_series_from_frame(frame, metric="cvr")
    total = sum(len(v) for v in series.values())
    assert total < len(frame), "low-denominator rows should have been dropped"


def test_unsupported_metric_is_rejected(paid):
    with pytest.raises(ValueError, match="Unsupported metric"):
        fd.build_series_from_frame(paid, metric="vibes")


# --- Degenerate inputs -----------------------------------------------------


def test_too_few_points_yields_nothing_rather_than_crashing():
    points = [{"timestamp": f"t{i}", "value": float(i)} for i in range(5)]
    assert fd.detect_local(points) == []


def test_flat_series_flags_nothing():
    points = [{"timestamp": f"t{i}", "value": 7.0} for i in range(80)]
    assert fd.detect_local(points) == []


def test_empty_series_is_handled():
    result = fd.detect_timeseries_anomalies({}, requested_backend="local")
    assert result["anomalies"] == []
    assert result["evaluated_points"] == 0


# --- The endpoint ----------------------------------------------------------


def test_endpoint_is_scoped_per_tenant(paid):
    admin = asyncio.run(api.forecast_anomalies(user=ADMIN))
    apple = asyncio.run(api.forecast_anomalies(user=USERS["apple@anomai.io"]))

    assert apple["total_anomalies"] < admin["total_anomalies"]
    permitted = set(apple["scope_campaigns"])
    leaked = {a["campaign_id"] for a in apple["anomalies"]} - permitted
    assert not leaked, f"forecast leaked campaigns outside scope: {leaked}"


def test_endpoint_names_the_backend(paid):
    result = asyncio.run(api.forecast_anomalies(user=ADMIN))
    assert result["backend"] in {"local", "bigquery"}
    assert result["engine"]


def test_endpoint_rejects_an_unknown_metric(paid):
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc:
        asyncio.run(api.forecast_anomalies(metric="vibes", user=ADMIN))
    assert exc.value.status_code == 400


# --- bqml.py is no longer dead code ---------------------------------------


def test_bqml_module_is_reachable_from_the_detector():
    """It was 153 lines nothing imported. The BigQuery path now calls into it."""
    import inspect

    source = inspect.getsource(fd.detect_bigquery)
    assert "from backend.ml_models import bqml" in source
    assert "run_daily_pipeline" in source


def test_bqml_still_exposes_the_arima_plus_sql():
    import inspect

    from backend.ml_models import bqml

    sql = inspect.getsource(bqml.train_bqml_model)
    assert "ARIMA_PLUS" in sql
    assert "CREATE OR REPLACE MODEL" in sql

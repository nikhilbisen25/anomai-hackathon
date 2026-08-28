"""Pub/Sub push consumer for AnomAI telemetry.

Receives push deliveries from the telemetry subscription, normalizes each
message into the raw_telemetry row shape, and streams it into BigQuery.

Cloud Run enforces the OIDC check via roles/run.invoker before the request
reaches this process, so there is no token verification here.

Response contract with Pub/Sub:
  204  row written (or intentionally skipped) -> ack
  400  payload could not be parsed            -> nack, retried, then dead-lettered
  503  BigQuery write failed                  -> nack, retried with backoff
"""

import base64
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any, Dict, Optional

from fastapi import FastAPI, Request, Response
from google.cloud import bigquery

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("ingestion-consumer")

PROJECT_ID = os.environ.get("GCP_PROJECT") or os.environ.get("GOOGLE_CLOUD_PROJECT")
BQ_DATASET = os.environ.get("BQ_DATASET", "anomai_staging")
BQ_RAW_TABLE = os.environ.get("BQ_RAW_TABLE", "raw_telemetry")
ENVIRONMENT = os.environ.get("ENVIRONMENT", "unknown")

app = FastAPI(title="AnomAI Ingestion Consumer")

_client: Optional[bigquery.Client] = None


def get_client() -> bigquery.Client:
    """Lazily construct the BigQuery client so import never fails at cold start."""
    global _client
    if _client is None:
        _client = bigquery.Client(project=PROJECT_ID)
    return _client


def _table_id() -> str:
    return f"{PROJECT_ID}.{BQ_DATASET}.{BQ_RAW_TABLE}"


def _as_int(value: Any) -> Optional[int]:
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


def _as_float(value: Any) -> Optional[float]:
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _as_timestamp(value: Any) -> Optional[str]:
    """Coerce the source timestamp to RFC 3339 UTC, which BigQuery accepts directly."""
    if value in (None, ""):
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(float(value), tz=timezone.utc).isoformat()
    text = str(value).strip().replace("Z", "+00:00")
    for parser in (
        lambda s: datetime.fromisoformat(s),
        lambda s: datetime.strptime(s, "%Y-%m-%d %H:%M:%S"),
        lambda s: datetime.strptime(s, "%Y-%m-%d"),
    ):
        try:
            parsed = parser(text)
        except ValueError:
            continue
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=timezone.utc)
        return parsed.astimezone(timezone.utc).isoformat()
    return None


def normalize(payload: Dict[str, Any], message_id: Optional[str],
              attributes: Dict[str, str]) -> Optional[Dict[str, Any]]:
    """Map an incoming telemetry message onto the raw_telemetry schema.

    Returns None when the message carries neither a record_id nor a usable
    timestamp, since both columns are REQUIRED in the table.
    """
    now = datetime.now(tz=timezone.utc).isoformat()

    record_id = payload.get("record_id") or payload.get("id") or message_id
    event_ts = _as_timestamp(payload.get("timestamp") or payload.get("event_timestamp"))

    if not record_id or not event_ts:
        return None

    # cpa_$ is the column name in the CSV sources; cpa is the BigQuery column.
    cpa = payload.get("cpa", payload.get("cpa_$"))

    return {
        "record_id": str(record_id),
        "event_timestamp": event_ts,
        "ingested_at": now,
        "brand": payload.get("brand") or attributes.get("brand"),
        "source_channel": payload.get("source_channel") or attributes.get("source_channel") or "paid",
        "campaign_id": payload.get("campaign_id"),
        "use_case": payload.get("use_case"),
        "impressions": _as_int(payload.get("impressions")),
        "clicks": _as_int(payload.get("clicks")),
        "spend": _as_float(payload.get("spend")),
        "conversions": _as_int(payload.get("conversions")),
        "cpa": _as_float(cpa),
        "revenue": _as_float(payload.get("revenue")),
        "bounce_rate": _as_float(payload.get("bounce_rate")),
        "pubsub_message_id": message_id,
        "raw_payload": json.dumps(payload),
    }


@app.get("/healthz")
async def healthz() -> Dict[str, str]:
    return {"status": "ok", "environment": ENVIRONMENT, "table": _table_id()}


@app.post("/pubsub/push")
async def pubsub_push(request: Request) -> Response:
    try:
        envelope = await request.json()
    except Exception:
        log.warning("push body was not JSON")
        return Response(status_code=400)

    message = (envelope or {}).get("message")
    if not isinstance(message, dict):
        log.warning("push envelope had no message field")
        return Response(status_code=400)

    message_id = message.get("messageId") or message.get("message_id")
    attributes = message.get("attributes") or {}
    encoded = message.get("data")

    if not encoded:
        # A message with attributes but no body is a valid keepalive; ack it.
        log.info("message %s had no data; acking", message_id)
        return Response(status_code=204)

    try:
        payload = json.loads(base64.b64decode(encoded).decode("utf-8"))
    except Exception:
        log.warning("message %s data was not base64-encoded JSON", message_id)
        return Response(status_code=400)

    if not isinstance(payload, dict):
        log.warning("message %s decoded to %s, expected object", message_id, type(payload).__name__)
        return Response(status_code=400)

    row = normalize(payload, message_id, attributes)
    if row is None:
        log.warning("message %s lacked record_id or timestamp; dead-lettering", message_id)
        return Response(status_code=400)

    try:
        errors = get_client().insert_rows_json(
            _table_id(),
            [row],
            # Best-effort dedupe across Pub/Sub redeliveries.
            row_ids=[row["record_id"]],
        )
    except Exception:
        log.exception("BigQuery insert raised for message %s", message_id)
        return Response(status_code=503)

    if errors:
        # Schema mismatches will never succeed on retry, so send them to the DLQ.
        log.error("BigQuery rejected message %s: %s", message_id, errors)
        return Response(status_code=400)

    return Response(status_code=204)

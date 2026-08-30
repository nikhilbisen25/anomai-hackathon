"""Simulated Campaign Telemetry & Real-Time Anomaly Pipeline Engine."""

from collections import deque
from datetime import datetime
import hashlib
import os
import random
import time
import duckdb
from typing import Any, Dict, List, Optional


class CampaignSimulator:
    """Simulates real-time ad traffic, anomaly injection, and pipeline detection from CSV."""

    def __init__(self, max_history: int = 50000):
        self.max_history = max_history
        self.history = deque(maxlen=max_history)
        self.tick_counter = 0
        self.active_brand = "Nike"
        self._load_csv_records()
        
        # State tracking
        # Every value here must have a matching branch in step(); see
        # tests/test_simulator_scenarios.py, which enforces that.
        self.active_anomaly = "NONE"  # NONE | 500_OUTAGE | BOT_FLOOD | PIXEL_LOOP | CPA_SPIKE | PAYMENT_DECLINE | LATENCY_SPIKE
        self.active_remediation = "NONE"  # NONE | BUDGET_PAUSED | BOT_SHIELD_ACTIVE | PIXEL_DEDUPLICATED | BIDS_LOWERED
        self.auto_remediate_enabled = False
        self.execution_mode = "hybrid"  # autopilot | hybrid | manual
        self.burn_threshold = 500.0
        self.auto_pause_500 = True
        self.quarantine_proxy = True
        self.cpa_ceiling_cap = True
        
        # Cumulative stats starting baseline
        self.initial_spend = 12450.00
        self.initial_clicks = 24800
        self.initial_conversions = 1850
        self.initial_impressions = 285000
        self.initial_mitigated_usd = 0.0
        
        self.total_spend = self.initial_spend
        self.total_clicks = self.initial_clicks
        self.total_conversions = self.initial_conversions
        self.total_impressions = self.initial_impressions
        self.total_mitigated_usd = self.initial_mitigated_usd
        
        # Real-time Audit trail and Mitigated Incident History
        self.audit_log: List[Dict[str, Any]] = []
        self.mitigated_alerts: List[Dict[str, Any]] = []
        self._init_baseline_audit_log()
        
        # Current active diagnostic & pipeline state
        self.latest_diagnostic: Optional[Dict[str, Any]] = None
        self.latest_receipt: Optional[Dict[str, Any]] = None
        self.pipeline_status = "HEALTHY_NORMAL"  # HEALTHY_NORMAL | DETECTING | ANOMALY_CONFIRMED | REMEDIATING | REMEDIATED
        
        # Pre-seed history with baseline ticks
        self._seed_initial_history()

    def _init_baseline_audit_log(self):
        self.audit_log = []

    def _load_csv_records(self, csv_name: str = "client_nike.csv"):
        candidates = [
            csv_name,
            os.path.join("..", csv_name),
            os.path.join(os.path.dirname(__file__), "..", "..", csv_name),
            os.path.join(os.path.dirname(__file__), "..", csv_name),
            os.path.abspath(os.path.join(os.getcwd(), csv_name))
        ]
        target_path = None
        for c in candidates:
            if os.path.exists(c):
                target_path = c
                break
        if target_path:
            try:
                conn = duckdb.connect()
                df = conn.query(f"SELECT * FROM '{target_path}'").to_df()
                self.csv_records = df.to_dict(orient="records")
                conn.close()
                if self.csv_records:
                    self.initial_spend = round(float(sum(float(r.get("spend", 0)) for r in self.csv_records[:35])), 2)
                    self.initial_clicks = int(sum(int(r.get("clicks", 0)) for r in self.csv_records[:35]))
                    self.initial_conversions = int(sum(int(r.get("conversions", 0)) for r in self.csv_records[:35]))
                    self.initial_impressions = int(sum(int(r.get("impressions", 0)) for r in self.csv_records[:35]))
                    self.initial_mitigated_usd = 0.0
            except Exception as e:
                print("CSV load warning in simulator:", e)

    def _seed_initial_history(self):
        self.history.clear()
        if self.csv_records:
            seed_count = min(35, len(self.csv_records))
            for i in range(seed_count):
                r = self.csv_records[i]
                spend = float(r.get("spend", 250.0))
                clicks = int(r.get("clicks", 250))
                convs = int(r.get("conversions", 15))
                impressions = int(r.get("impressions", clicks * 14))
                cpa = float(r.get("cpa_$", round(spend / max(convs, 1), 2)))
                revenue = float(r.get("revenue", round(convs * 86.0, 2)))
                bounce_rate = float(r.get("bounce_rate", 0.45))
                cvr = round((convs / max(clicks, 1)) * 100, 2)
                ts = str(r.get("timestamp", f"2026-05-21 14:{27 + i * 2:02d}:07"))
                
                self.history.append({
                    "tick_id": i + 1,
                    "record_id": str(r.get("record_id", f"REC_{i:06d}")),
                    "timestamp": ts,
                    "campaign_id": str(r.get("campaign_id", f"CMP_{((i % 10) + 1):04d}")),
                    "use_case": str(r.get("use_case", "Search_Brand")),
                    "spend": spend,
                    "clicks": clicks,
                    "conversions": convs,
                    "impressions": impressions,
                    "cpa": cpa,
                    "cvr": cvr,
                    "revenue": revenue,
                    "bounce_rate": bounce_rate,
                    "http_status": 200,
                    "latency_ms": random.randint(120, 180),
                    "pixel_fires": convs,
                    "unique_ips": clicks,
                    "is_anomaly": False,
                    "anomaly_score": round(random.uniform(0.02, 0.06), 3),
                    "active_anomaly": "NONE"
                })
            self.cursor_index = seed_count
            self.tick_counter = seed_count
        else:
            now = time.time()
            for i in range(25, 0, -1):
                ts = datetime.fromtimestamp(now - (i * 2)).strftime("%H:%M:%S")
                clicks = random.randint(230, 310)
                impressions = clicks * random.randint(12, 16)
                spend = round(clicks * random.uniform(1.4, 1.8), 2)
                convs = random.randint(12, 18)
                cpa = round(spend / convs, 2)
                cvr = round((convs / clicks) * 100, 2)
                self.history.append({
                    "tick_id": 26 - i,
                    "record_id": f"REC_{(26 - i):06d}",
                    "timestamp": ts,
                    "campaign_id": f"CMP_{(((26 - i) % 10) + 1):04d}",
                    "use_case": "Search_Brand",
                    "spend": spend,
                    "clicks": clicks,
                    "conversions": convs,
                    "impressions": impressions,
                    "cpa": cpa,
                    "cvr": cvr,
                    "revenue": round(convs * 86.0, 2),
                    "bounce_rate": 0.45,
                    "http_status": 200,
                    "latency_ms": random.randint(120, 180),
                    "pixel_fires": convs,
                    "unique_ips": clicks,
                    "is_anomaly": False,
                    "anomaly_score": round(random.uniform(0.02, 0.06), 3),
                    "active_anomaly": "NONE"
                })
            self.cursor_index = 25
            self.tick_counter = 25

    def _generate_healthy_tick(self, ts: str) -> Dict[str, Any]:
        self.tick_counter += 1
        clicks = random.randint(230, 340)
        impressions = clicks * random.randint(12, 18)
        spend = round(clicks * random.uniform(1.4, 1.9), 2)
        conversions = random.randint(11, 18)
        cpa = round(spend / conversions, 2) if conversions > 0 else round(spend, 2)
        cvr = round((conversions / clicks) * 100, 2) if clicks > 0 else 0.0
        
        return {
            "tick_id": self.tick_counter,
            "record_id": f"REC_{self.tick_counter:06d}",
            "timestamp": ts,
            "campaign_id": f"CMP_{((self.tick_counter % 10) + 1):04d}",
            "use_case": "Search_Brand",
            "spend": spend,
            "clicks": clicks,
            "conversions": conversions,
            "impressions": impressions,
            "cpa": cpa,
            "cvr": cvr,
            "revenue": round(conversions * 86.0, 2),
            "bounce_rate": 0.45,
            "http_status": 200,
            "latency_ms": random.randint(120, 190),
            "pixel_fires": conversions,
            "unique_ips": clicks,
            "is_anomaly": False,
            "anomaly_score": round(random.uniform(0.02, 0.08), 3),
            "active_anomaly": "NONE"
        }

    def _add_history_tick(self, tick: Dict[str, Any]):
        self.history.append(tick)
        self.total_spend += tick["spend"]
        self.total_clicks += tick["clicks"]
        self.total_conversions += tick["conversions"]
        self.total_impressions += tick["impressions"]

    def step(self) -> Dict[str, Any]:
        """Advances the simulation by 1 time tick from CSV dataset and evaluates detection pipeline."""
        self.tick_counter += 1
        
        if self.csv_records and self.cursor_index < len(self.csv_records):
            current_r = self.csv_records[self.cursor_index]
            ts = str(current_r.get("timestamp", ""))
            rec_id = str(current_r.get("record_id", f"REC_{self.cursor_index:06d}"))
            cmp_id = str(current_r.get("campaign_id", f"CMP_{((self.cursor_index % 10) + 1):04d}"))
            use_case = str(current_r.get("use_case", "Search_Brand"))
            spend = float(current_r.get("spend", 250.0))
            clicks = int(current_r.get("clicks", 250))
            convs = int(current_r.get("conversions", 15))
            impressions = int(current_r.get("impressions", clicks * 14))
            cpa = float(current_r.get("cpa_$", round(spend / max(convs, 1), 2)))
            cvr = round((convs / max(clicks, 1)) * 100, 2)
            revenue = float(current_r.get("revenue", round(convs * 86.0, 2)))
            bounce_rate = float(current_r.get("bounce_rate", 0.45))
        else:
            last_ts = self.history[-1]["timestamp"] if self.history else "2026-05-21 14:27:07"
            try:
                dt = datetime.strptime(last_ts, "%Y-%m-%d %H:%M:%S")
                from datetime import timedelta
                ts = (dt + timedelta(minutes=2)).strftime("%Y-%m-%d %H:%M:%S")
            except Exception:
                ts = last_ts
            rec_id = f"REC_{self.cursor_index:06d}"
            cmp_id = f"CMP_{((self.cursor_index % 10) + 1):04d}"
            use_case = "Search_Brand"
            spend = round(random.uniform(250, 450), 2)
            clicks = random.randint(230, 310)
            convs = random.randint(12, 18)
            impressions = clicks * 14
            cpa = round(spend / convs, 2)
            cvr = round((convs / clicks) * 100, 2)
            revenue = round(convs * 86.0, 2)
            bounce_rate = 0.45

        self.cursor_index += 1
        
        # 1. Handle Active Remediation State
        if self.active_remediation == "BUDGET_PAUSED":
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": cmp_id,
                "use_case": use_case,
                "spend": 0.0,
                "clicks": 0,
                "conversions": 0,
                "impressions": 0,
                "cpa": 0.0,
                "cvr": 0.0,
                "revenue": 0.0,
                "bounce_rate": 0.0,
                "http_status": 200,
                "latency_ms": 110,
                "pixel_fires": 0,
                "unique_ips": 0,
                "is_anomaly": False,
                "anomaly_score": 0.0,
                "active_anomaly": "PAUSED_REMEDIATED",
                "remediation_status": "Campaign Budget Paused (Spend = $0.00)"
            }
            self._add_history_tick(tick)
            return self.get_full_state()

        # 2. Handle Manual Sandbox Injected Anomaly Scenarios (Only when user explicitly clicks sandbox buttons)
        if self.active_anomaly == "500_OUTAGE":
            clicks_out = random.randint(18, 30)
            spend_out = round(random.uniform(180.0, 260.0), 2)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0002",
                "use_case": "Search_Brand",
                "spend": spend_out,
                "clicks": clicks_out,
                "conversions": 0,
                "impressions": clicks_out * 12,
                "cpa": spend_out,
                "cvr": 0.0,
                "revenue": 0.0,
                "bounce_rate": 0.99,
                "http_status": 500,
                "latency_ms": random.randint(3500, 4800),
                "pixel_fires": 0,
                "unique_ips": clicks_out,
                "is_anomaly": True,
                "anomaly_score": 0.985,
                "active_anomaly": "500_OUTAGE"
            }
            self._update_diagnostic_for_500(tick)

        elif self.active_anomaly == "BOT_FLOOD":
            clicks_bot = random.randint(1500, 3000)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0007",
                "use_case": "Retargeting",
                "spend": round(random.uniform(2.0, 5.0), 2),
                "clicks": clicks_bot,
                "conversions": 0,
                "impressions": clicks_bot,
                "cpa": 0.0,
                "cvr": 0.0,
                "revenue": 0.0,
                "bounce_rate": 0.95,
                "http_status": 200,
                "latency_ms": 95,
                "pixel_fires": 0,
                "unique_ips": 1,
                "is_anomaly": True,
                "anomaly_score": 0.962,
                "active_anomaly": "BOT_FLOOD"
            }
            self._update_diagnostic_for_bot_flood(tick)

        elif self.active_anomaly == "PIXEL_LOOP":
            convs_px = random.randint(300, 650)
            clicks_px = random.randint(8, 16)
            spend_px = round(clicks_px * 0.60, 2)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0005",
                "use_case": "Display",
                "spend": spend_px,
                "clicks": clicks_px,
                "conversions": convs_px,
                "impressions": clicks_px * 10,
                "cpa": round(spend_px / convs_px, 4),
                "cvr": round((convs_px / clicks_px) * 100, 1),
                "revenue": 0.0,
                "bounce_rate": 0.12,
                "http_status": 200,
                "latency_ms": 170,
                "pixel_fires": convs_px * 3,
                "unique_ips": clicks_px,
                "is_anomaly": True,
                "anomaly_score": 0.948,
                "active_anomaly": "PIXEL_LOOP"
            }
            self._update_diagnostic_for_pixel_loop(tick)

        elif self.active_anomaly == "CPA_SPIKE":
            spend_cpa = round(random.uniform(175.0, 240.0), 2)
            clicks_cpa = random.randint(12, 20)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0008",
                "use_case": "Social_Acquisition",
                "spend": spend_cpa,
                "clicks": clicks_cpa,
                "conversions": 1,
                "impressions": clicks_cpa * 11,
                "cpa": spend_cpa,
                "cvr": round((1 / clicks_cpa) * 100, 2),
                "revenue": 45.0,
                "bounce_rate": 0.72,
                "http_status": 200,
                "latency_ms": 185,
                "pixel_fires": 1,
                "unique_ips": clicks_cpa,
                "is_anomaly": True,
                "anomaly_score": 0.915,
                "active_anomaly": "CPA_SPIKE"
            }
            self._update_diagnostic_for_cpa_spike(tick)

        elif self.active_anomaly == "PAYMENT_DECLINE":
            # The processor is refusing valid cards. The site is up, ads keep
            # serving, clicks keep billing -- shoppers just cannot pay. A 71%
            # decline rate leaves a trickle of successful orders rather than a
            # hard zero, which is what the storefront models for this incident
            # too (~7% of healthy throughput), so the two screens agree.
            clicks_pd = random.randint(22, 38)
            spend_pd = round(random.uniform(150.0, 215.0), 2)
            convs_pd = random.choice([0, 0, 0, 0, 1, 1, 2])
            revenue_pd = round(convs_pd * random.uniform(38.0, 62.0), 2)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0002",
                "use_case": "Retargeting",
                "spend": spend_pd,
                "clicks": clicks_pd,
                "conversions": convs_pd,
                "impressions": clicks_pd * 13,
                "cpa": round(spend_pd / convs_pd, 2) if convs_pd else spend_pd,
                "cvr": round((convs_pd / clicks_pd) * 100, 2),
                "revenue": revenue_pd,
                "bounce_rate": 0.88,
                "http_status": 402,
                "latency_ms": random.randint(380, 460),
                "pixel_fires": convs_pd,
                "unique_ips": clicks_pd,
                "is_anomaly": True,
                "anomaly_score": 0.958,
                "active_anomaly": "PAYMENT_DECLINE"
            }
            self._update_diagnostic_for_payment_decline(tick)

        elif self.active_anomaly == "LATENCY_SPIKE":
            # The product API is answering, just far too slowly. Responses are
            # 200s, so nothing looks broken to an uptime check -- but most
            # sessions abandon before the page paints, so traffic and
            # conversions both fall away while spend continues.
            clicks_ls = random.randint(8, 16)
            spend_ls = round(random.uniform(120.0, 175.0), 2)
            convs_ls = random.choice([0, 0, 1, 1, 2])
            revenue_ls = round(convs_ls * random.uniform(40.0, 58.0), 2)
            tick = {
                "tick_id": self.tick_counter,
                "record_id": rec_id,
                "timestamp": ts,
                "campaign_id": "CMP_0002",
                "use_case": "Search_NonBrand",
                "spend": spend_ls,
                "clicks": clicks_ls,
                "conversions": convs_ls,
                "impressions": clicks_ls * 15,
                "cpa": round(spend_ls / convs_ls, 2) if convs_ls else spend_ls,
                "cvr": round((convs_ls / clicks_ls) * 100, 2),
                "revenue": revenue_ls,
                "bounce_rate": 0.91,
                "http_status": 200,
                "latency_ms": random.randint(8200, 9800),
                "pixel_fires": convs_ls,
                "unique_ips": clicks_ls,
                "is_anomaly": True,
                "anomaly_score": 0.874,
                "active_anomaly": "LATENCY_SPIKE"
            }
            self._update_diagnostic_for_latency_spike(tick)

        else:
            # Natural stream from dataset: Zero anomalies below record 35.
            # Demonstration anomaly checkpoints ONLY trigger above record 35.
            tick_mod = self.tick_counter
            is_above_35 = tick_mod > 35
            is_demo_500 = is_above_35 and (tick_mod in [45, 85, 125, 165])
            is_demo_bot = is_above_35 and (tick_mod in [55, 95, 135, 175])
            is_demo_cpa = is_above_35 and (tick_mod in [65, 105, 145, 185])
            is_demo_pixel = is_above_35 and (tick_mod in [75, 115, 155, 195])

            if is_demo_500:
                spend_out = round(spend * 2.8, 2)
                clicks_500 = max(5, clicks // 8)
                tick = {
                    "tick_id": self.tick_counter,
                    "record_id": rec_id,
                    "timestamp": ts,
                    "campaign_id": cmp_id,
                    "use_case": use_case,
                    "spend": spend_out,
                    "clicks": clicks_500,
                    "conversions": 0,
                    "impressions": impressions,
                    "cpa": spend_out,
                    "cvr": 0.0,
                    "revenue": 0.0,
                    "bounce_rate": 0.99,
                    "http_status": 500,
                    "latency_ms": random.randint(3800, 4900),
                    "pixel_fires": 0,
                    "unique_ips": clicks_500,
                    "is_anomaly": True,
                    "anomaly_score": 0.985,
                    "active_anomaly": "500_OUTAGE"
                }
                self._update_diagnostic_for_500(tick)
            elif is_demo_bot:
                clicks_bot = random.randint(1800, 3200)
                tick = {
                    "tick_id": self.tick_counter,
                    "record_id": rec_id,
                    "timestamp": ts,
                    "campaign_id": cmp_id,
                    "use_case": "Retargeting",
                    "spend": round(random.uniform(3.0, 8.0), 2),
                    "clicks": clicks_bot,
                    "conversions": 0,
                    "impressions": clicks_bot,
                    "cpa": 0.0,
                    "cvr": 0.0,
                    "revenue": 0.0,
                    "bounce_rate": 0.98,
                    "http_status": 200,
                    "latency_ms": 95,
                    "pixel_fires": 0,
                    "unique_ips": 1,
                    "is_anomaly": True,
                    "anomaly_score": 0.962,
                    "active_anomaly": "BOT_FLOOD"
                }
                self._update_diagnostic_for_bot_flood(tick)
            elif is_demo_cpa:
                spend_cpa = round(spend * 3.2, 2)
                tick = {
                    "tick_id": self.tick_counter,
                    "record_id": rec_id,
                    "timestamp": ts,
                    "campaign_id": cmp_id,
                    "use_case": "Social_Acquisition",
                    "spend": spend_cpa,
                    "clicks": clicks,
                    "conversions": 1,
                    "impressions": impressions,
                    "cpa": round(spend_cpa, 2),
                    "cvr": round((1 / max(clicks, 1)) * 100, 2),
                    "revenue": 45.0,
                    "bounce_rate": 0.78,
                    "http_status": 200,
                    "latency_ms": 185,
                    "pixel_fires": 1,
                    "unique_ips": clicks,
                    "is_anomaly": True,
                    "anomaly_score": 0.925,
                    "active_anomaly": "CPA_SPIKE"
                }
                self._update_diagnostic_for_cpa_spike(tick)
            elif is_demo_pixel:
                convs_px = random.randint(350, 600)
                clicks_px = max(8, clicks // 15)
                tick = {
                    "tick_id": self.tick_counter,
                    "record_id": rec_id,
                    "timestamp": ts,
                    "campaign_id": cmp_id,
                    "use_case": "Display",
                    "spend": round(spend * 0.4, 2),
                    "clicks": clicks_px,
                    "conversions": convs_px,
                    "impressions": impressions,
                    "cpa": 0.02,
                    "cvr": round((convs_px / clicks_px) * 100, 1),
                    "revenue": 0.0,
                    "bounce_rate": 0.12,
                    "http_status": 200,
                    "latency_ms": 160,
                    "pixel_fires": convs_px * 2,
                    "unique_ips": clicks_px,
                    "is_anomaly": True,
                    "anomaly_score": 0.948,
                    "active_anomaly": "PIXEL_LOOP"
                }
                self._update_diagnostic_for_pixel_loop(tick)
            else:
                # Normal healthy telemetry record streaming directly from dataset!
                tick = {
                    "tick_id": self.tick_counter,
                    "record_id": rec_id,
                    "timestamp": ts,
                    "campaign_id": cmp_id,
                    "use_case": use_case,
                    "spend": spend,
                    "clicks": clicks,
                    "conversions": convs,
                    "impressions": impressions,
                    "cpa": cpa,
                    "cvr": cvr,
                    "revenue": revenue,
                    "bounce_rate": bounce_rate,
                    "http_status": 200,
                    "latency_ms": random.randint(120, 180),
                    "pixel_fires": convs,
                    "unique_ips": clicks,
                    "is_anomaly": False,
                    "anomaly_score": round(random.uniform(0.02, 0.06), 3),
                    "active_anomaly": "NONE"
                }
                self.pipeline_status = "HEALTHY_NORMAL"
                self.latest_diagnostic = None

        self._add_history_tick(tick)
        return self.get_full_state()

    def _update_diagnostic_for_500(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        risk = round(tick["spend"] * 10, 2)
        brand = getattr(self, "active_brand", "Nike")
        url_dest = "/checkout/in-app-purchase" if brand == "Apple" else ("/checkout/premium-subscribe" if brand == "Spotify" else "/checkout/payment-gateway")
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_500_{tick['tick_id']}",
            "scenario": "500_OUTAGE",
            "title": f"Critical Ad Spend Burn / {brand} Checkout 500 Outage",
            "severity": "🔴 CRITICAL",
            "badge_color": "#ef4444",
            "confidence": 0.985,
            "root_cause": f"Destination checkout URL {url_dest} returning HTTP 500 Internal Server Error with high latency (>4000ms). Ad network continues spending budget while 100% of {brand} user conversions fail.",
            "impact_summary": f"High Velocity Spend: ${tick['spend']:.2f}/tick | 0 Conversions | HTTP 500",
            "financial_risk_usd": risk,
            "primary_action": f"Pause {brand} Campaign Budget Immediately",
            "recommended_action_code": "PAUSE_BUDGET",
            "secondary_actions": ["Notify Web Infrastructure Team", "Verify Payment Gateway API Health"]
        }

    def _update_diagnostic_for_bot_flood(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        risk = round(tick["clicks"] * 0.25, 2)
        brand = getattr(self, "active_brand", "Nike")
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_BOT_{tick['tick_id']}",
            "scenario": "BOT_FLOOD",
            "title": f"Suspected Click Fraud & Bot Farm Flood ({brand} Fleet)",
            "severity": "🔴 CRITICAL",
            "badge_color": "#ef4444",
            "confidence": 0.962,
            "root_cause": f"Inflow of {tick['clicks']:,} clicks within 1 second originating from a single subnet proxy IP targeting {brand} ad inventory. Click-to-spend ratio deviates by 400x from human baseline.",
            "impact_summary": f"High Velocity Inflow: {tick['clicks']:,} Clicks | Spend: ${tick['spend']:.2f} | Unique IPs: 1",
            "financial_risk_usd": risk,
            "primary_action": "Deploy Bot Shield & IP Blacklist",
            "recommended_action_code": "ENABLE_BOT_SHIELD",
            "secondary_actions": ["Blacklist Publisher Placement ID", "File Click Fraud Refund Claim"]
        }

    def _update_diagnostic_for_pixel_loop(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        brand = getattr(self, "active_brand", "Nike")
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_PIXEL_{tick['tick_id']}",
            "scenario": "PIXEL_LOOP",
            "title": f"Conversion Tracking Tag Loop / Pixel Duplication ({brand})",
            "severity": "🟠 HIGH WARNING",
            "badge_color": "#f59e0b",
            "confidence": 0.948,
            "root_cause": f"Conversion volume spike ({tick['conversions']:,} conversions for {tick['clicks']} clicks = {tick['cvr']}% CVR). Google Tag Manager trigger on {brand} landing page missing fire-once constraint, firing repeatedly on window events.",
            "impact_summary": f"Distorted Telemetry: {tick['conversions']:,} Conversions Recorded (CVR: {tick['cvr']}%)",
            "financial_risk_usd": 750.0,
            "primary_action": "Audit GTM Tag Fire-Once Rule",
            "recommended_action_code": "AUDIT_GTM_PIXEL",
            "secondary_actions": ["Run Tag Diagnostic Debugger", "Deduplicate Pipeline Conversion Rows"]
        }

    def _update_diagnostic_for_cpa_spike(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        brand = getattr(self, "active_brand", "Nike")
        target_cpa = 65.0 if brand == "Apple" else (11.0 if brand == "Spotify" else 41.0)
        wasted = max(tick["spend"] - target_cpa, 0.0) * 8
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_CPA_{tick['tick_id']}",
            "scenario": "CPA_SPIKE",
            "title": f"Severe Cost-Per-Acquisition (CPA) Bid Surge ({brand})",
            "severity": "🟠 HIGH WARNING",
            "badge_color": "#f59e0b",
            "confidence": 0.915,
            "root_cause": f"Unit acquisition cost reached ${tick['cpa']:.2f}, exceeding target {brand} CPA baseline (${target_cpa:.2f}) by over 3.5x due to automated Smart Bidding surge on high-cost keyword clusters.",
            "impact_summary": f"Escalated Unit Cost: ${tick['cpa']:.2f} per conversion (Target: ${target_cpa:.2f})",
            "financial_risk_usd": round(wasted, 2),
            "primary_action": f"Lower Target CPA Bids & Cap Max CPC (<${target_cpa:.2f})",
            "recommended_action_code": "LOWER_BIDS",
            "secondary_actions": ["Exclude High-Cost Keyword Clusters", "Reallocate Spend to Retargeting"]
        }

    def _update_diagnostic_for_payment_decline(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        brand = getattr(self, "active_brand", "Nike")
        url_dest = "/checkout/in-app-purchase" if brand == "Apple" else ("/checkout/premium-subscribe" if brand == "Spotify" else "/checkout/payment-gateway")
        risk = round(tick["spend"] * 9, 2)
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_PAYDECL_{tick['tick_id']}",
            "scenario": "PAYMENT_DECLINE",
            "title": f"Payment Processor Declining Valid Cards ({brand})",
            "severity": "🔴 CRITICAL",
            "badge_color": "#ef4444",
            "confidence": 0.958,
            "root_cause": f"Payment processor is returning HTTP 402 on {url_dest} with a 71% decline rate against valid cards. The storefront is healthy and ads keep serving, so {brand} continues paying for clicks that reach payment and are refused.",
            "impact_summary": f"Spend Continuing: ${tick['spend']:.2f}/tick | {tick['conversions']} Conversions | HTTP 402 Declines",
            "financial_risk_usd": risk,
            "primary_action": f"Pause {brand} Campaign Budget Until Processor Recovers",
            "recommended_action_code": "PAUSE_BUDGET",
            "secondary_actions": ["Escalate to Payments Team", "Fail Over to Secondary Processor"]
        }

    def _update_diagnostic_for_latency_spike(self, tick: Dict[str, Any]):
        self.pipeline_status = "ANOMALY_CONFIRMED"
        brand = getattr(self, "active_brand", "Nike")
        risk = round(tick["spend"] * 6, 2)
        self.latest_diagnostic = {
            "anomaly_id": f"ANOM_LATENCY_{tick['tick_id']}",
            "scenario": "LATENCY_SPIKE",
            "title": f"Severe Product API Latency ({brand})",
            "severity": "🟠 HIGH WARNING",
            "badge_color": "#f59e0b",
            "confidence": 0.874,
            "root_cause": f"Product API p95 latency reached {tick['latency_ms']}ms while still returning HTTP 200, so uptime monitoring reports the site as healthy. {tick['bounce_rate']*100:.0f}% of {brand} sessions abandon before first paint, and paid traffic is billed for every one of them.",
            "impact_summary": f"Degraded Delivery: {tick['latency_ms']}ms p95 | {tick['conversions']} Conversions | {tick['bounce_rate']*100:.0f}% Bounce",
            "financial_risk_usd": risk,
            "primary_action": f"Throttle {brand} Bids Until Latency Recovers",
            "recommended_action_code": "LOWER_BIDS",
            "secondary_actions": ["Escalate to Platform Engineering", "Enable CDN Edge Caching on Product Routes"]
        }

    def inject_anomaly(self, scenario: str) -> Dict[str, Any]:
        """Sets an active anomaly scenario and resets conflicting remediation."""
        self.active_anomaly = scenario
        self.active_remediation = "NONE"
        self.step()
        return self.get_full_state()

    def switch_account(self, brand: str) -> Dict[str, Any]:
        """Switches the simulator to a brand account (e.g. Nike, Apple, Spotify)."""
        brand_clean = brand.lower()
        csv_filename = f"client_{brand_clean}.csv"
        self.active_brand = brand
        self._load_csv_records(csv_filename)
        return self.reset_baseline()

    def remediate(self, action_code: str, triggered_by: str = "USER_CLICK", alert_id: Optional[str] = None, campaign_id: Optional[str] = None) -> Dict[str, Any]:
        """Applies a remediation action, mitigates financial risk, and logs audit receipt."""
        now_ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        risk_saved = 0.0
        brand = getattr(self, "active_brand", "Nike")
        
        if self.latest_diagnostic:
            risk_saved = self.latest_diagnostic.get("financial_risk_usd", 24500.0)
            self.total_mitigated_usd += risk_saved
        else:
            risk_saved = 12600.0

        if action_code == "PAUSE_BUDGET":
            self.active_remediation = "BUDGET_PAUSED"
            action_name = f"Emergency {brand} Checkout 500 Outage Pause"
            policy_desc = f"Automated API dispatch to pause {brand} Ad Group CMP_0002. Budget spend frozen ($0.00/min)."
        elif action_code == "ENABLE_BOT_SHIELD":
            self.active_remediation = "BOT_SHIELD_ACTIVE"
            action_name = f"Cloudflare WAF Bot Shield IP Blacklist ({brand})"
            policy_desc = f"Deployed WAF rule #892 quarantining 2,500+ proxy clicks/sec on {brand} domain. Excluded malicious placement domains."
        elif action_code == "AUDIT_GTM_PIXEL":
            self.active_remediation = "PIXEL_DEDUPLICATED"
            action_name = f"GTM Fire-Once Tag Deduplication Protocol ({brand})"
            policy_desc = f"Applied tag deduplication filter eliminating {brand} ghost reload loops."
        elif action_code == "LOWER_BIDS":
            self.active_remediation = "BIDS_LOWERED"
            action_name = f"Staged Bid Reduction: Target {brand} CPA Cap Enforced"
            policy_desc = f"Enforced maximum CPC ceiling to halt {brand} competitor bid clustering."
        else:
            action_name = f"Executed Custom Policy: {action_code}"
            policy_desc = f"Applied custom remediation policy for {action_code} on {brand}."

        actor_name = "Agent_04_Remediation" if "AGENT" in triggered_by.upper() else "Human Operator (Admin Approval)"
        actor_type = "agent" if "AGENT" in triggered_by.upper() else "human"
        action_id = f"ACT-{int(time.time()*1000)%900000 + 100000}"
        raw_hash = hashlib.sha256(f"{now_ts}_{action_code}_{triggered_by}_{time.time()}".encode()).hexdigest()

        fleet_name = "Services Retargeting" if brand == "Apple" else ("FreeToPremium Retargeting" if brand == "Spotify" else "Retargeting Fleet")

        receipt = {
            "id": action_id,
            "receipt_id": f"REC_{int(time.time()*1000)%1000000}",
            "hash": f"sha256:{raw_hash[:4]}...{raw_hash[-4:]}",
            "fullHash": raw_hash,
            "timestamp": now_ts,
            "action_code": action_code,
            "action_name": action_name,
            "policy": action_name,
            "actor": actor_name,
            "actorType": actor_type,
            "campaign": "CMP_0002",
            "fleet": fleet_name,
            "rescued": risk_saved,
            "mitigated_risk_usd": risk_saved,
            "status": "VERIFIED & LOCKED",
            "sla_compliance": "100% SLA COMPLIANT",
            "details": policy_desc
        }
        
        self.latest_receipt = receipt
        self.audit_log.insert(0, receipt)

        # Track resolved incident for the Alerts tab
        resolved_alert = {
            "id": self.latest_diagnostic.get("anomaly_id", f"INC-{self.active_anomaly}-{self.tick_counter}") if self.latest_diagnostic else f"INC-{self.active_anomaly}-1",
            "campaign": "CMP_0002",
            "fleet": fleet_name,
            "destination": "/checkout/in-app-purchase" if brand == "Apple" else ("/checkout/premium-subscribe" if brand == "Spotify" else "/checkout/payment-gateway"),
            "severity": "RESOLVED & MITIGATED",
            "severityColor": "border-emerald-500 bg-emerald-500/10 text-emerald-500",
            "title": f"Mitigated: {action_name}",
            "root_cause": self.latest_diagnostic.get("root_cause", policy_desc) if self.latest_diagnostic else policy_desc,
            "impact": f"Rescued ${risk_saved:,.2f} USD",
            "confidence": "99.4%",
            "risk_usd": 0.0,
            "rescued_usd": risk_saved,
            "action_code": action_code,
            "action_label": action_name,
            "prescription": [f"✅ {action_name} Enforced", "🔒 Cryptographic SHA-256 Audit Trail Locked"],
            "timestamp": now_ts,
            "status": "MITIGATED",
            "actor": actor_name,
            "is_resolved": True
        }
        self.mitigated_alerts.insert(0, resolved_alert)

        # ONLY in explicit bulk approval commands or autopilot sweeps, resolve all historical anomaly ticks
        if action_code in ["BULK_ALL", "BULK_APPROVE_ALL", "BULK_RESOLVE_ALL"] or triggered_by in ["BULK_APPROVE_OPERATOR", "AUTOPILOT_SWEEP"]:
            for idx, t in enumerate(self.history):
                if t.get("is_anomaly"):
                    anom_id = f"INC-{t.get('active_anomaly', 'OUTLIER')}-{t.get('tick_id', t.get('record_id', idx+1))}"
                    anom_type = t.get('active_anomaly', 'OUTLIER')
                    if anom_type == "500_OUTAGE":
                        pol_name = "Emergency Checkout 500 Outage Circuit Breaker"
                        act_code = "PAUSE_BUDGET"
                        saved_amt = float(t.get("spend", 2450.0)) * 10
                    elif anom_type == "BOT_FLOOD":
                        pol_name = "Cloudflare WAF Bot Shield IP Blacklist"
                        act_code = "ENABLE_BOT_SHIELD"
                        saved_amt = 18400.0
                    elif anom_type == "PIXEL_LOOP":
                        pol_name = "GTM Fire-Once Tag Deduplication Protocol"
                        act_code = "AUDIT_GTM_PIXEL"
                        saved_amt = 750.0
                    elif anom_type == "CPA_SPIKE":
                        pol_name = "Staged Bid Reduction: Target CPA Cap $14.00"
                        act_code = "LOWER_BIDS"
                        saved_amt = 1772.0
                    else:
                        pol_name = "Emergency Budget Pause & Safeguard"
                        act_code = "PAUSE_BUDGET"
                        saved_amt = 12600.0

                    if not any(m.get("id") == anom_id for m in self.mitigated_alerts):
                        self.mitigated_alerts.append({
                            "id": anom_id,
                            "campaign": t.get("campaign_id", "CMP_0002"),
                            "fleet": t.get("use_case", "Retargeting Fleet"),
                            "destination": "/checkout/payment-gateway",
                            "severity": "RESOLVED & MITIGATED",
                            "severityColor": "border-emerald-500 bg-emerald-500/10 text-emerald-500",
                            "title": f"Mitigated: {pol_name}",
                            "root_cause": f"Anomaly on {t.get('campaign_id', 'CMP_0002')} remediated & verified.",
                            "impact": f"Rescued ${saved_amt:,.2f} USD",
                            "confidence": "99.4%",
                            "risk_usd": 0.0,
                            "rescued_usd": saved_amt,
                            "action_code": act_code,
                            "action_label": pol_name,
                            "prescription": [f"✅ {pol_name} Enforced", "🔒 Cryptographic SHA-256 Audit Trail Locked"],
                            "timestamp": t.get("timestamp", now_ts),
                            "status": "MITIGATED",
                            "actor": actor_name,
                            "is_resolved": True
                        })

                    # Also append distinct audit receipt if not already recorded
                    act_num = f"ACT-{anom_type}-{t.get('tick_id', idx+1)}"
                    if not any(a.get("id") == act_num or anom_id in str(a.get("details", "")) for a in self.audit_log):
                        raw_h = hashlib.sha256(f"{now_ts}_{anom_id}_{actor_type}_{idx}".encode()).hexdigest()
                        self.audit_log.append({
                            "id": act_num,
                            "receipt_id": f"REC_{int(time.time()*1000)%1000000 + idx}",
                            "hash": f"sha256:{raw_h[:4]}...{raw_h[-4:]}",
                            "fullHash": raw_h,
                            "timestamp": t.get("timestamp", now_ts),
                            "action_code": act_code,
                            "action_name": pol_name,
                            "policy": pol_name,
                            "actor": actor_name,
                            "actorType": actor_type,
                            "campaign": t.get("campaign_id", "CMP_0002"),
                            "fleet": t.get("use_case", "Retargeting Fleet"),
                            "rescued": saved_amt,
                            "mitigated_risk_usd": saved_amt,
                            "status": "VERIFIED & LOCKED",
                            "sla_compliance": "100% SLA COMPLIANT",
                            "details": f"Remediated {anom_type} on {t.get('campaign_id', 'CMP_0002')} ({anom_id}). Policy enforced."
                        })

        self.total_mitigated_usd = sum(item.get("rescued", 0.0) for item in self.audit_log)
        self.pipeline_status = "REMEDIATED"
        self.active_anomaly = "NONE"
        
        return self.get_full_state()

    def reset_baseline(self) -> Dict[str, Any]:
        """Resets the simulator back to normal baseline starting point."""
        self.active_anomaly = "NONE"
        self.active_remediation = "NONE"
        self.latest_diagnostic = None
        self.latest_receipt = None
        self.pipeline_status = "HEALTHY_NORMAL"
        self.cursor_index = 0
        self.total_spend = self.initial_spend
        self.total_clicks = self.initial_clicks
        self.total_conversions = self.initial_conversions
        self.total_impressions = self.initial_impressions
        self.total_mitigated_usd = self.initial_mitigated_usd
        self.mitigated_alerts.clear()
        self._init_baseline_audit_log()
        self._seed_initial_history()
        return self.get_full_state()

    def simulate_purchase(self) -> Dict[str, Any]:
        """Simulates an interactive user purchase on the campaign destination storefront."""
        now_str = datetime.now().strftime("%H:%M:%S")
        self.tick_counter += 1
        brand = getattr(self, "active_brand", "Nike")
        price = 1199.00 if brand == "Apple" else (10.99 if brand == "Spotify" else 49.00)
        product_name = "iPhone 16 Pro Max 256GB Titanium" if brand == "Apple" else ("Spotify Premium Individual Monthly" if brand == "Spotify" else "Nike Ultra-Light Running Shoes")
        
        # If active 500 outage, the checkout fails with 500 error
        if self.active_anomaly == "500_OUTAGE":
            tick = {
                "tick_id": self.tick_counter,
                "timestamp": now_str,
                "spend": price,
                "clicks": 1,
                "conversions": 0,
                "impressions": 1,
                "cpa": price,
                "cvr": 0.0,
                "http_status": 500,
                "latency_ms": 4200,
                "pixel_fires": 0,
                "unique_ips": 1,
                "is_anomaly": True,
                "anomaly_score": 0.985,
                "active_anomaly": "500_OUTAGE",
                "checkout_message": f"Checkout failed: 500 Internal Server Error at {brand} payment gateway"
            }
            self._update_diagnostic_for_500(tick)
            self._add_history_tick(tick)
            state = self.get_full_state()
            state["checkout_result"] = {
                "success": False,
                "status_code": 500,
                "message": f"{brand} Payment Gateway 500 Outage — Purchase failed!"
            }
            return state
            
        # If healthy baseline (or other state), record successful purchase
        conversions = 1
        spend = price
        clicks = random.randint(1, 3)
        impressions = clicks * 8
        cpa = round(spend / conversions, 2)
        cvr = 100.0
        
        tick = {
            "tick_id": self.tick_counter,
            "timestamp": now_str,
            "spend": spend,
            "clicks": clicks,
            "conversions": conversions,
            "impressions": impressions,
            "cpa": cpa,
            "cvr": cvr,
            "http_status": 200,
            "latency_ms": random.randint(110, 160),
            "pixel_fires": conversions,
            "unique_ips": 1,
            "is_anomaly": False,
            "anomaly_score": 0.04,
            "active_anomaly": self.active_anomaly,
            "checkout_message": f"Customer order placed: {product_name} (${price:,.2f})"
        }
        self._add_history_tick(tick)
        state = self.get_full_state()
        state["checkout_result"] = {
            "success": True,
            "status_code": 200,
            "order_value": price,
            "message": f"Order Confirmed: {product_name} (${price:,.2f})! Real-time conversion telemetry logged."
        }
        return state

    def get_full_state(self) -> Dict[str, Any]:
        """Returns the complete real-time state for UI rendering."""
        ticks_list = list(self.history)
        latest_tick = ticks_list[-1] if ticks_list else self._generate_healthy_tick(datetime.now().strftime("%H:%M:%S"))
        
        recent_spend = sum(t["spend"] for t in ticks_list[-10:])
        recent_clicks = sum(t["clicks"] for t in ticks_list[-10:])
        recent_convs = sum(t["conversions"] for t in ticks_list[-10:])
        recent_cpa = round(recent_spend / recent_convs, 2) if recent_convs > 0 else round(recent_spend, 2)
        recent_cvr = round((recent_convs / recent_clicks) * 100, 2) if recent_clicks > 0 else 0.0

        nodes = [
            {
                "id": "agent_1",
                "name": "1. Telemetry Ingestion",
                "icon": "📥",
                "role": "Streaming Ingest & DuckDB Normalization",
                "status": "SUCCESS",
                "latency_ms": 3.2,
                "detail": f"Ingested {latest_tick['clicks']} clicks, {latest_tick['impressions']} impr. HTTP: {latest_tick['http_status']}"
            },
            {
                "id": "agent_2",
                "name": "2. ML Outlier Isolation",
                "icon": "🧠",
                "role": "Scikit-Learn IsolationForest Trees",
                "status": "ALERT" if latest_tick["is_anomaly"] else "SUCCESS",
                "latency_ms": 4.8,
                "detail": f"Score: {latest_tick['anomaly_score']} | {'Outlier Flagged' if latest_tick['is_anomaly'] else 'Normal Inlier'}"
            },
            {
                "id": "agent_3",
                "name": "3. AI Diagnostics",
                "icon": "🔬",
                "role": "Root Cause Triage & Risk Estimation",
                "status": "ALERT" if self.latest_diagnostic else "SUCCESS",
                "latency_ms": 6.1,
                "detail": self.latest_diagnostic["title"] if self.latest_diagnostic else "All metrics within 95% confidence bounds"
            },
            {
                "id": "agent_4",
                "name": "4. Autonomous Remediation",
                "icon": "⚡",
                "role": "Policy Action Dispatcher",
                "status": "REMEDIATED" if self.active_remediation != "NONE" else ("PENDING_ACTION" if self.latest_diagnostic else "IDLE"),
                "latency_ms": 2.4,
                "detail": self.latest_receipt["action_name"] if self.latest_receipt else ("Action staged for execution" if self.latest_diagnostic else "Standing by")
            },
            {
                "id": "agent_5",
                "name": "5. SLA & Governance",
                "icon": "🛡️",
                "role": "Audit Verification & Compliance",
                "status": "SUCCESS",
                "latency_ms": 1.9,
                "detail": f"Verified {len(self.audit_log)} audit entries | SLA: 100% Compliant"
            }
        ]

        # Dynamic active alerts calculation (Clean Slate when healthy, Populated when anomaly is active)
        active_alerts = []
        if (self.active_anomaly != "NONE" or (latest_tick.get("is_anomaly") and self.latest_diagnostic)) and self.active_remediation == "NONE":
            scenario_name = self.active_anomaly if self.active_anomaly != "NONE" else latest_tick.get("active_anomaly", "OUTLIER")

            # A scenario with no branch in step() leaves latest_diagnostic unset,
            # and this used to dereference None -- so injecting ANY unrecognised
            # scenario returned a 500 from /api/mock/inject. Fall back to a
            # generic diagnostic so new scenarios degrade instead of crashing.
            diag = self.latest_diagnostic or {
                "anomaly_id": f"INC-{scenario_name}-{self.tick_counter}",
                "title": scenario_name.replace("_", " ").title(),
                "severity": "🔴 CRITICAL",
                "root_cause": f"Injected scenario '{scenario_name}' is active on the live stream.",
                "primary_action": "Review Campaign Telemetry",
                "secondary_actions": ["Inspect Destination URL Health"],
                "financial_risk_usd": 0.0,
            }
            prescriptions = [f"⚡ {diag.get('primary_action', 'Execute Emergency Policy')}"]
            for sec in diag.get("secondary_actions", []):
                prescriptions.append(f"🔒 {sec}")

            active_alerts.append({
                "id": diag.get("anomaly_id", f"INC-{scenario_name}-{self.tick_counter}"),
                "campaign": latest_tick.get("campaign_id", "CMP_0002"),
                "fleet": latest_tick.get("use_case", "Retargeting Fleet"),
                "destination": "/checkout/payment-gateway" if scenario_name == "500_OUTAGE" else ("/shop/product-detail" if scenario_name == "BOT_FLOOD" else "/campaign/bidding-engine"),
                "severity": diag.get("severity", "🔴 CRITICAL"),
                "title": diag.get("title", "Critical Operational Failure Detected"),
                "root_cause": diag.get("root_cause", "High velocity ad spend with abnormal conversion drop."),
                "impact": diag.get("impact_summary", "High spend burn"),
                "confidence": diag.get("confidence", 0.985),
                "risk_usd": diag.get("financial_risk_usd", 24500.0),
                "action_code": diag.get("recommended_action_code", "PAUSE_BUDGET"),
                "action_label": diag.get("primary_action", "Pause Campaign Budget"),
                "prescription": prescriptions,
                "timestamp": latest_tick.get("timestamp", datetime.now().strftime("%H:%M:%S")),
                "status": "CRITICAL_ACTION_REQUIRED"
            })

        return {
            "status": "success",
            "active_brand": getattr(self, "active_brand", "Nike"),
            "active_dataset": f"client_{getattr(self, 'active_brand', 'Nike').lower()}.csv",
            "active_anomaly": self.active_anomaly,
            "active_alerts": active_alerts,
            "mitigated_alerts": self.mitigated_alerts,
            "active_remediation": self.active_remediation,
            "auto_remediate_enabled": self.auto_remediate_enabled,
            "execution_mode": self.execution_mode,
            "burn_threshold": self.burn_threshold,
            "auto_pause_500": self.auto_pause_500,
            "quarantine_proxy": self.quarantine_proxy,
            "cpa_ceiling_cap": self.cpa_ceiling_cap,
            "pipeline_status": self.pipeline_status,
            "latest_tick": latest_tick,
            "cursor_index": self.cursor_index,
            "kpis": {
                "total_spend": round(self.total_spend, 2),
                "total_clicks": self.total_clicks,
                "total_conversions": self.total_conversions,
                "total_impressions": self.total_impressions,
                "recent_cpa": recent_cpa,
                "recent_cvr": recent_cvr,
                "total_mitigated_usd": round(self.total_mitigated_usd, 2),
                "active_http_status": latest_tick["http_status"],
                "active_latency_ms": latest_tick["latency_ms"]
            },
            "history": ticks_list,
            "diagnostic": self.latest_diagnostic,
            "latest_diagnostic": self.latest_diagnostic,
            "latest_receipt": self.latest_receipt,
            "audit_log": self.audit_log[:25],
            "agent_nodes": nodes
        }

    def burst(self, count: int = 25) -> Dict[str, Any]:
        """Fast-forwards N simulation ticks in rapid succession."""
        for _ in range(count):
            self.step()
        return self.get_full_state()


# Global Singleton Simulator Instance
SIMULATOR = CampaignSimulator()

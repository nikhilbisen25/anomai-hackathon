# Enterprise Marketing Telemetry & Multi-Agent Governance Architecture

## Executive Summary & Mathematical Specification

This document provides the definitive data dictionary, statistical derivation formulas, anomaly classification thresholds, and automated remediation action matrices for the **AnomAI Autonomous Ad Governance Platform**.

---

## 1. Supported Brand Profiles & Dataset Architecture

The platform supports multi-tenant enterprise data warehouses loaded via DuckDB SQL kernels.

| Brand Account | Target Dataset File | Total Ingested Rows | Avg. Spend / Tick | Target Baseline CPA | Primary Fleet Portfolios |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Nike Global** | `client_nike.csv` | **50,000 records** | $250.00 – $500.00 | $35.00 – $45.00 | Search Brand, Retargeting, Social Acquisition, Display Programmatic |
| **Apple Inc.** | `client_apple.csv` | **10,000 records** | $350.00 – $800.00 | $55.00 – $75.00 | Hardware Search, Services Retargeting, AppStore Acquisition, Display Global |
| **Spotify USA** | `client_spotify.csv` | **10,000 records** | $120.00 – $280.00 | $12.00 – $18.00 | Podcast Search, FreeToPremium Retargeting, Social Acquisition, WebApp Funnel |

---

## 2. Telemetry Schema & Field Definitions

Each tick in the dataset conforms to the canonical 11-column high-throughput schema:

```sql
CREATE TABLE streaming_ad_telemetry (
    record_id        VARCHAR PRIMARY KEY,    -- Unique tick UUID (e.g. REC_000045)
    timestamp        TIMESTAMP NOT NULL,     -- Ingestion timestamp (2-minute intervals)
    campaign_id      VARCHAR NOT NULL,       -- Ad campaign identifier (CMP_0001 to CMP_0010)
    use_case         VARCHAR NOT NULL,       -- Strategic fleet categorization
    impressions      BIGINT NOT NULL,        -- Total ad views served on ad exchanges
    clicks           BIGINT NOT NULL,        -- User clicks registered via tracking gateway
    spend            DOUBLE NOT NULL,        -- Total ad capital spent in USD
    conversions      BIGINT NOT NULL,        -- Verified backend checkout completions
    cpa_$            DOUBLE NOT NULL,        -- Realized Cost-Per-Acquisition ($)
    revenue          DOUBLE NOT NULL,        -- Attributed Gross Merchandise Value (GMV)
    bounce_rate      DOUBLE NOT NULL         -- Ratio of single-page sessions without event
);
```

---

## 3. Mathematical Formulas & Derived Metrics

All aggregate metrics computed in the DuckDB OLAP engine and displayed across the UI adhere to these exact formulas:

### A. Cost-Per-Acquisition ($\text{CPA}$)
$$\text{CPA} = \frac{\text{Spend}}{\max(\text{Conversions}, 1)}$$
* **Baseline Expectation:** Stable between $\$12.00$ and $\$75.00$ depending on brand tier.
* **Anomaly Condition:** Sudden $3\times$ to $5\times$ surge without corresponding conversion lift indicates bid runaway or checkout failure.

### B. Click-Through Rate ($\text{CTR}$)
$$\text{CTR} = \left( \frac{\text{Clicks}}{\max(\text{Impressions}, 1)} \right) \times 100\%$$
* **Healthy Range:** $1.8\% - 4.5\%$.

### C. Conversion Rate ($\text{CVR}$)
$$\text{CVR} = \left( \frac{\text{Conversions}}{\max(\text{Clicks}, 1)} \right) \times 100\%$$
* **Anomaly Case 1 ($\text{CVR} \to 0\%$ with high spend):** Indicates **HTTP 500 Outage** or broken payment gateway.
* **Anomaly Case 2 ($\text{CVR} > 200\%$ with low clicks):** Indicates **GTM Pixel Loop** firing duplicates on browser reload.

### D. Return on Ad Spend ($\text{ROAS}$)
$$\text{ROAS} = \frac{\text{Revenue}}{\max(\text{Spend}, 0.01)}$$

### E. Rescued Ad Capital ($\text{Mitigated Risk } \$)
$$\text{Rescued Capital} = \sum_{i \in \text{Mitigated Incidents}} \text{Projected Wasted Spend}_i$$
* **HTTP 500 Outage:** $\text{Risk} = \text{Spend} \times 10$ (Projected 10-tick burn before manual detection).
* **Bot Click Flood:** $\text{Risk} = \text{Clicks} \times \$0.25$ (Wasted CPC budget).
* **Pixel Loop:** $\text{Risk} = \$750.00$ (Ad exchange algorithmic overbidding risk).

---

## 4. Anomaly Taxonomy & Agent Action Matrix

When an anomaly triggers, the multi-agent DAG executes targeted diagnostics and selects the appropriate circuit breaker:

| Anomaly Type | Telemetry Signature | Root Cause Diagnostic | Autonomous Action | Policy Enforcement |
| :--- | :--- | :--- | :--- | :--- |
| **500 Outage** | $\text{Spend} \uparrow$, $\text{Conversions} = 0$, $\text{Bounce Rate} = 0.99$, $\text{HTTP } 500$ | Payment gateway callback crash causing 100% conversion failure | `PAUSE_BUDGET` | Google Ads API instant campaign pause to freeze spend ($0.00/min). |
| **Bot Click Flood** | $\text{Clicks} > 2,500/\text{sec}$, $\text{Bounce Rate} > 0.95$, $\text{Conversions} = 0$ | Malicious proxy click farm executing rapid HTTP requests | `ENABLE_BOT_SHIELD` | Cloudflare WAF rule deployment blacklisting offending subnet IPs. |
| **Pixel Loop** | $\text{Conversions} \gg \text{Clicks}$, $\text{CVR} > 200\%$, $\text{CPA} < \$0.05$ | GTM conversion tag missing single-fire deduplication constraint | `AUDIT_GTM_PIXEL` | Inject deduplication filter preventing phantom attribution. |
| **CPA Surge** | $\text{CPA} > 3.5\times \text{Baseline}$, $\text{Spend} \uparrow$ | Algorithmic smart-bidding runaway amidst competitor bid clustering | `LOWER_BIDS` | Enforce maximum target CPA ceiling cap ($14.00/conversion). |

---

## 5. Multi-Agent Execution Lifecycle (DAG)

```mermaid
flowchart TD
    A["1. Telemetry Ingestion Agent (DuckDB SQL Engine)"] --> B["2. ML Outlier Isolation Agent (Scikit-Learn IsolationForest)"]
    B -->|Outlier Detected Score < -0.15| C["3. Gemini AI Diagnostics Agent (Root Cause Reasoning & Risk Calculation)"]
    B -->|Nominal Score >= -0.15| Z["Pass-through (Zero LLM Waste)"]
    C --> D["4. Action Dispatcher Agent (Policy Circuit Breaker & API Execution)"]
    D --> E["5. Governance & Compliance Agent (SHA-256 Cryptographic Audit Receipt)"]
```

1. **Agent 01 (Ingestion):** Sub-4ms streaming batch ingestion, normalizes schemas, and maintains in-memory DuckDB table.
2. **Agent 02 (ML Detector):** Evaluates 100 decision trees via IsolationForest without LLM latency or cost.
3. **Agent 03 (Gemini Diagnostics):** Invoked conditionally **only** for flagged outliers to reason over telemetry and quantify financial exposure in USD.
4. **Agent 04 (Remediation):** Dispatches circuit breakers according to the active authority policy (`Autopilot`, `Hybrid`, or `Manual`).
5. **Agent 05 (Governance):** Stamps a tamper-evident SHA-256 cryptographic receipt into the immutable governance ledger.

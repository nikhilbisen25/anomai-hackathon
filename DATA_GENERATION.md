# AnomAI Data Generation & Simulation Guide

This document explains the synthetic data generation pipeline, the generated dataset, and the real-world marketing anomalies the ML model detects.

## Generated Files
- **`client_nike.csv`**: A human-readable flat file containing 50,000 rows of marketing campaign data.
- **`client_nike.duckdb`**: The optimized analytical database (acting as our local BigQuery replacement).

## Core Data Metrics Explained
Each row in the dataset represents an advertising campaign's performance at a specific timestamp. 
- **`impressions`**: How many times our digital ad was shown on screens.
- **`clicks`**: How many people actually clicked the ad to visit our website.
- **`spend`**: The actual marketing dollars we paid to ad platforms (Google/Meta) for those clicks.
- **`conversions`**: The number of people who successfully bought a product or signed up.
- **`revenue`**: The actual monetary value gained from those purchases.
- **`cpa_$` (Cost Per Acquisition)**: The average cost to acquire one customer (`spend` / `conversions`). A very high CPA means the campaign is bleeding money.
- **`bounce_rate`**: The percentage of people who clicked the ad but immediately left the site.

## Simulated Real-World Anomalies

The script `backend/database/generate_data.py` injects three critical disasters into the synthetic data. The Isolation Forest ML model (`backend/ml_models/isolation_forest.py`) detects these mathematically.

### 1. The "Spam Bot Attack" Scenario
*   **What happens to the data:** `clicks` multiply by 10x, `bounce_rate` spikes to 99%, and `conversions` drop to 0.
*   **Business Impact:** Malicious bots are clicking our ads, burning our daily budget without generating real customers. Our ML model flags this outlier so the AI agents can block the IPs.

### 2. The "Broken Checkout" (Tracking Error) Scenario
*   **What happens to the data:** `spend` and `clicks` remain completely normal, but `conversions` flatline to exactly 0.
*   **Business Impact:** The ad is working perfectly, but the website's payment gateway is down (e.g., HTTP 500 error). We are paying to send customers to a broken website. 

### 3. The "Runaway Budget Spike" Scenario
*   **What happens to the data:** The `spend` suddenly multiplies by 5x, and the `cpa_$` (Cost Per Acquisition) skyrockets far beyond profitable margins.
*   **Business Impact:** A human marketer made a mistake in the ad platform settings, allowing the platform to overcharge us for traffic. 

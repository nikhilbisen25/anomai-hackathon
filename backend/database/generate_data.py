import os
import duckdb
import numpy as np
import pandas as pd
import random
from datetime import datetime, timedelta

BRAND_CONFIGS = {
    "nike": {
        "num_samples": 50000,
        "csv_path": "client_nike.csv",
        "db_path": "client_nike.duckdb",
        "use_cases": ["Search_Brand", "Retargeting", "Social_Acquisition", "Display", "Search_NonBrand"],
        "cpc_range": (1.0, 2.5),
        "cvr_range": (0.03, 0.07),
        "rev_per_conv": (50, 150)
    },
    "apple": {
        "num_samples": 10000,
        "csv_path": "client_apple.csv",
        "db_path": "client_apple.duckdb",
        "use_cases": ["Hardware_Search", "Services_Retargeting", "AppStore_Acquisition", "Display_Global"],
        "cpc_range": (2.0, 4.5),
        "cvr_range": (0.04, 0.08),
        "rev_per_conv": (120, 400)
    },
    "spotify": {
        "num_samples": 10000,
        "csv_path": "client_spotify.csv",
        "db_path": "client_spotify.duckdb",
        "use_cases": ["Podcast_Search", "FreeToPremium_Retargeting", "Social_Acquisition", "WebApp_Funnel"],
        "cpc_range": (0.4, 1.2),
        "cvr_range": (0.05, 0.12),
        "rev_per_conv": (10, 40)
    }
}

def generate_brand_data(brand_key: str = "nike") -> pd.DataFrame:
    """Generates synthetic e-commerce / ad campaign dataset for a specific brand."""
    cfg = BRAND_CONFIGS.get(brand_key.lower(), BRAND_CONFIGS["nike"])
    num_samples = cfg["num_samples"]
    print(f"Generating synthetic dataset for '{brand_key}' ({num_samples} samples)...")
    
    campaigns = [f"CMP_{i:04d}" for i in range(1, 11)]
    use_cases = cfg["use_cases"]
    cpc_min, cpc_max = cfg["cpc_range"]
    cvr_min, cvr_max = cfg["cvr_range"]
    rev_min, rev_max = cfg["rev_per_conv"]
    
    data = []
    base_time = datetime.now() - timedelta(days=90)
    
    for i in range(num_samples):
        timestamp = base_time + timedelta(minutes=i*2)
        campaign_id = random.choice(campaigns)
        use_case = random.choice(use_cases)
        
        # Base realistic metrics
        impressions = random.randint(1000, 15000)
        ctr = random.uniform(0.015, 0.045)
        clicks = int(impressions * ctr)
        
        cpc = random.uniform(cpc_min, cpc_max)
        spend = clicks * cpc
        
        cvr = random.uniform(cvr_min, cvr_max)
        conversions = int(clicks * cvr)
        conversions = conversions if conversions > 0 else 1
        
        cpa = round(spend / conversions, 2)
        revenue = round(conversions * random.uniform(rev_min, rev_max), 2)
        bounce_rate = round(random.uniform(0.35, 0.65), 2)
        
        # Inject realistic anomalies (~5% of data across all brands)
        is_anomaly_injected = random.random() < 0.05
        if is_anomaly_injected:
            anomaly_type = random.choice(["SPAM_BOT", "TRACKING_ERROR", "BUDGET_SPIKE"])
            if anomaly_type == "SPAM_BOT":
                clicks *= random.randint(6, 12)
                bounce_rate = 0.99
                conversions = 0
            elif anomaly_type == "TRACKING_ERROR":
                conversions = 0
                revenue = 0.0
            elif anomaly_type == "BUDGET_SPIKE":
                spend *= random.uniform(3.5, 7.5)
                cpa = round(spend / max(1, conversions), 2)
        
        data.append({
            "record_id": f"REC_{i:06d}",
            "timestamp": timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "campaign_id": campaign_id,
            "use_case": use_case,
            "impressions": impressions,
            "clicks": clicks,
            "spend": round(spend, 2),
            "conversions": conversions,
            "cpa_$": cpa,
            "revenue": revenue,
            "bounce_rate": bounce_rate
        })
        
    df = pd.DataFrame(data)
    return df

def save_to_duckdb_and_csv(df: pd.DataFrame, csv_path: str, db_path: str):
    root_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    full_csv = os.path.join(root_dir, csv_path)
    full_db = os.path.join(root_dir, db_path)
    
    df.to_csv(full_csv, index=False)
    print(f"Data saved to '{full_csv}' ({len(df)} rows) successfully!")
    
    conn = duckdb.connect(full_db)
    conn.execute("CREATE OR REPLACE TABLE synthetic_data AS SELECT * FROM df")
    result = conn.execute("SELECT count(*), avg(spend) FROM synthetic_data").fetchone()
    print(f"DuckDB '{full_db}' -> Row Count: {result[0]}, Avg(spend): {result[1]:.4f}")
    conn.close()

def main():
    for brand in ["nike", "apple", "spotify"]:
        cfg = BRAND_CONFIGS[brand]
        df = generate_brand_data(brand)
        save_to_duckdb_and_csv(df, cfg["csv_path"], cfg["db_path"])

if __name__ == "__main__":
    main()

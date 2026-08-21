"""DuckDB + Scikit-Learn engine to detect anomalies in campaign data."""

import os
import duckdb
import pandas as pd
from sklearn.ensemble import IsolationForest

def load_data(csv_path: str = "client_nike.csv") -> pd.DataFrame:
    """Loads campaign CSV data into a Pandas DataFrame using DuckDB."""
    if not os.path.exists(csv_path):
        parent_path = os.path.join("..", csv_path)
        if os.path.exists(parent_path):
            csv_path = parent_path
            
    if not os.path.exists(csv_path):
        # Fallback to an empty dataframe with correct schema if not generated yet
        return pd.DataFrame(columns=["record_id", "timestamp", "campaign_id", "use_case", "impressions", "clicks", "spend", "conversions", "cpa_$", "revenue", "bounce_rate"])

    print(f"Loading data from '{csv_path}' using DuckDB...")
    df = duckdb.query(f"SELECT * FROM '{csv_path}' LIMIT 1000").to_df() # Limit for speed in API response
    return df

def detect_anomalies(df: pd.DataFrame, contamination: float = 0.05) -> pd.DataFrame:
    """Trains an IsolationForest model on campaign metrics.
    
    Adds an 'is_anomaly' boolean column to the DataFrame.
    """
    if df.empty:
        df["is_anomaly"] = []
        return df
        
    # Features relevant to ad campaign anomalies
    features = ["impressions", "clicks", "spend", "conversions", "cpa_$", "bounce_rate"]
    
    # Fill NA values just in case
    df[features] = df[features].fillna(0)
    
    # Initialize IsolationForest model
    model = IsolationForest(
        contamination=contamination,
        random_state=42,
        n_jobs=1
    )
    
    # IsolationForest returns -1 for anomalies and 1 for inliers (normal)
    predictions = model.fit_predict(df[features])
    df["is_anomaly"] = predictions == -1
    
    # Also calculate an anomaly score (optional, but good for UI)
    scores = model.decision_function(df[features])
    df["anomaly_score"] = scores
    
    return df

def main():
    df = load_data("client_nike.csv")
    if not df.empty:
        df = detect_anomalies(df, contamination=0.05)
        print("\n--- Detected Anomalies ---")
        anomalies = df[df["is_anomaly"]]
        print(anomalies.to_string(index=False))

if __name__ == "__main__":
    main()

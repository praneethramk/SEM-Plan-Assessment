import pandas as pd
from pathlib import Path

# Paths
FILTERED_KEYWORDS_FILE = Path(__file__).parent.parent / "data" / "filtered_keywords.csv"
SCORED_KEYWORDS_FILE = Path(__file__).parent.parent / "data" / "scored_keywords.csv"

# Default weights for scoring
WEIGHTS = {
    "avg_monthly_searches": 0.5,
    "avg_bid": 0.3,
    "competition": 0.2
}

def load_filtered_keywords() -> pd.DataFrame:
    """Load filtered keywords CSV."""
    if not FILTERED_KEYWORDS_FILE.exists():
        raise FileNotFoundError(f"Missing file: {FILTERED_KEYWORDS_FILE}")
    return pd.read_csv(FILTERED_KEYWORDS_FILE)

def normalize_column(series: pd.Series) -> pd.Series:
    """Normalize a numeric column to range [0, 1]."""
    min_val = series.min()
    max_val = series.max()
    if max_val == min_val:
        return pd.Series([0.0] * len(series))
    return (series - min_val) / (max_val - min_val)

def prepare_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Ensure numeric columns/types and derive avg_bid and numeric competition."""
    # Normalize competition strings like High/Medium/Low to numeric before coercion
    if "competition" in df.columns and df["competition"].dtype == object:
        comp_map = {"high": 0.9, "medium": 0.6, "low": 0.3}
        df["competition"] = (
            df["competition"].astype(str).str.strip().str.lower().map(comp_map).fillna(0)
        )

    for col in ["avg_monthly_searches", "top_of_page_bid_low", "top_of_page_bid_high", "competition"]:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0)

    # Calculate average bid if bid columns exist
    if "top_of_page_bid_low" in df.columns and "top_of_page_bid_high" in df.columns:
        df["avg_bid"] = (df["top_of_page_bid_low"] + df["top_of_page_bid_high"]) / 2
    else:
        df["avg_bid"] = 0

    return df

def calculate_score(df: pd.DataFrame) -> pd.DataFrame:
    """Calculate keyword score using weighted normalized values."""
    # Normalize relevant columns
    for col in ["avg_monthly_searches", "avg_bid", "competition"]:
        if col in df.columns:
            df[f"{col}_norm"] = normalize_column(df[col])
        else:
            df[f"{col}_norm"] = 0

    # Weighted score
    df["score"] = (
        df["avg_monthly_searches_norm"] * WEIGHTS["avg_monthly_searches"] +
        df["avg_bid_norm"] * WEIGHTS["avg_bid"] +
        df["competition_norm"] * WEIGHTS["competition"]
    )

    return df.sort_values(by="score", ascending=False).reset_index(drop=True)

if __name__ == "__main__":
    df = load_filtered_keywords()
    df = prepare_dataframe(df)
    df = calculate_score(df)

    SCORED_KEYWORDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(SCORED_KEYWORDS_FILE, index=False)

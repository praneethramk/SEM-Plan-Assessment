import pandas as pd
from pathlib import Path

# Paths
KEYWORDS_BRAND_FILE = Path(__file__).parent.parent / "data" / "keywords_brand.csv"
KEYWORDS_COMPETITOR_FILE = Path(__file__).parent.parent / "data" / "keywords_competitor.csv"
MERGED_KEYWORDS_FILE = Path(__file__).parent.parent / "data" / "merged_keywords.csv"
FILTERED_KEYWORDS_FILE = Path(__file__).parent.parent / "data" / "filtered_keywords.csv"
KWP_METRICS_FILE = Path(__file__).parent.parent / "data" / "kwp_metrics.csv"

MIN_SEARCH_VOLUME = 500  # Threshold for filtering

def load_keywords(file_path: Path) -> pd.DataFrame:
    """Load keywords CSV and ensure proper structure."""
    if not file_path.exists():
        raise FileNotFoundError(f"Missing file: {file_path}")
    df = pd.read_csv(file_path)
    if "keyword" not in df.columns:
        raise ValueError(f"{file_path} must have a 'keyword' column")
    return df

def merge_and_dedupe(df_list: list) -> pd.DataFrame:
    """Merge multiple DataFrames and remove duplicates (case-insensitive)."""
    combined_df = pd.concat(df_list, ignore_index=True)
    combined_df["keyword_clean"] = combined_df["keyword"].str.strip().str.lower()
    deduped_df = combined_df.drop_duplicates(subset=["keyword_clean"])
    deduped_df.drop(columns=["keyword_clean"], inplace=True)
    deduped_df.reset_index(drop=True, inplace=True)
    return deduped_df

def filter_by_search_volume(df: pd.DataFrame, min_volume: int) -> pd.DataFrame:
    """Filter by search volume if column exists; otherwise, return df unchanged."""
    if "avg_monthly_searches" not in df.columns:
        return df  # No filtering possible
    return df[df["avg_monthly_searches"] >= min_volume].reset_index(drop=True)

if __name__ == "__main__":
    # Load both keyword lists
    brand_df = load_keywords(KEYWORDS_BRAND_FILE)
    competitor_df = load_keywords(KEYWORDS_COMPETITOR_FILE)

    # Merge and deduplicate
    merged_df = merge_and_dedupe([brand_df, competitor_df])

    # If Keyword Planner metrics file exists, merge it in by case-insensitive keyword
    if KWP_METRICS_FILE.exists():
        kwp_df = pd.read_csv(KWP_METRICS_FILE)
        if "keyword" in kwp_df.columns:
            kwp_df = kwp_df.copy()
            kwp_df["keyword_clean"] = kwp_df["keyword"].astype(str).str.strip().str.lower()
            merged_df["keyword_clean"] = merged_df["keyword"].astype(str).str.strip().str.lower()

            # Drop duplicate KWP rows on the key to avoid exploding during merge
            kwp_df = kwp_df.drop_duplicates(subset=["keyword_clean"])  

            # Avoid bringing duplicate 'keyword' column from KWP
            cols_to_drop = [c for c in ["keyword"] if c in kwp_df.columns]
            merged_df = merged_df.merge(
                kwp_df.drop(columns=cols_to_drop),
                on="keyword_clean",
                how="left",
            )
            # Clean helper columns
            if "keyword_clean" in merged_df.columns:
                merged_df.drop(columns=["keyword_clean"], inplace=True)
    MERGED_KEYWORDS_FILE.parent.mkdir(parents=True, exist_ok=True)
    merged_df.to_csv(MERGED_KEYWORDS_FILE, index=False)

    # Filter by search volume if available
    filtered_df = filter_by_search_volume(merged_df, MIN_SEARCH_VOLUME)
    filtered_df.to_csv(FILTERED_KEYWORDS_FILE, index=False)

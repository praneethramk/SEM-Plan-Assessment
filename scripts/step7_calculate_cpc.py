import os
import json
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).parent.parent
SCORED_KEYWORDS_FILE = ROOT_DIR / "data" / "scored_keywords.csv"
VALIDATED_INPUTS_FILE = ROOT_DIR / "data" / "inputs_validated.json"
OUTPUT_SHOPPING_FILE = ROOT_DIR / "outputs" / "shopping_cpc.csv"

# Configurable defaults
DEFAULT_TOP_K = 20
CONVERSION_RATE_KEY = "conversion_rate"

def load_inputs():
    if not VALIDATED_INPUTS_FILE.exists():
        raise FileNotFoundError(f"Missing validated inputs at {VALIDATED_INPUTS_FILE}")
    with open(VALIDATED_INPUTS_FILE, "r", encoding="utf-8") as f:
        return json.load(f)

def load_scored_keywords():
    if not SCORED_KEYWORDS_FILE.exists():
        raise FileNotFoundError(f"Missing scored keywords at {SCORED_KEYWORDS_FILE}")
    df = pd.read_csv(SCORED_KEYWORDS_FILE)
    if "keyword" not in df.columns:
        raise ValueError("scored_keywords.csv must contain a 'keyword' column")

    numeric_cols = ["avg_monthly_searches", "top_of_page_bid_low", "top_of_page_bid_high", "competition", "score"]
    for c in numeric_cols:
        if c not in df.columns:
            df[c] = 0.0

    df["avg_monthly_searches"] = pd.to_numeric(df["avg_monthly_searches"], errors="coerce").fillna(0.0)
    df["top_of_page_bid_low"] = pd.to_numeric(df["top_of_page_bid_low"], errors="coerce").fillna(0.0)
    df["top_of_page_bid_high"] = pd.to_numeric(df["top_of_page_bid_high"], errors="coerce").fillna(df["top_of_page_bid_low"])
    df["competition"] = df["competition"].fillna(0.0)
    df["score"] = pd.to_numeric(df["score"], errors="coerce").fillna(0.0)
    return df

def normalize_competition(val):
    if pd.isna(val):
        return 0.5
    try:
        v = float(val)
        if v > 1:
            v = min(100.0, max(0.0, v)) / 100.0
        return min(1.0, max(0.0, v))
    except Exception:
        s = str(val).strip().lower()
        if "high" in s: return 0.9
        if "medium" in s: return 0.6
        if "low" in s: return 0.3
        return 0.5

def compute_suggested_cpc_range(bid_low, bid_high, comp_norm):
    try:
        bid_low = float(bid_low)
    except:
        bid_low = 0.0
    try:
        bid_high = float(bid_high)
    except:
        bid_high = bid_low

    suggested_low = bid_low * (1 - 0.1 * (1 - comp_norm))
    suggested_high = bid_high * (1 + 0.1 * comp_norm)

    low = round(min(suggested_low, suggested_high), 2)
    high = round(max(suggested_low, suggested_high), 2)
    mid = round((low + high) / 2.0, 2)

    # Always return 3 values, even if both are zero
    return low, high, mid

def allocate_budget(df_top, total_budget):
    weights = (df_top["score"] * df_top["avg_monthly_searches"]).copy()
    if weights.sum() == 0:
        weights = df_top["score"].copy()
    if weights.sum() == 0:
        weights = pd.Series([1.0] * len(df_top), index=df_top.index)

    weights = weights.clip(lower=0.0)
    total_weight = weights.sum()
    allocations = (weights / total_weight) * total_budget
    return allocations

def main():
    inputs = load_inputs()

    budgets = inputs.get("budgets", {})
    shopping_budget = float(budgets.get("shopping", 0.0))
    conversion_rate = float(inputs.get(CONVERSION_RATE_KEY, 0.02))
    target_cpa = inputs.get("target_cpa", None)

    df = load_scored_keywords()

    top_k = int(inputs.get("shopping_items_count", DEFAULT_TOP_K))
    df_sorted = df.sort_values(by="score", ascending=False).reset_index(drop=True)
    df_top = df_sorted.head(top_k).copy()
    if df_top.empty:
        raise ValueError("No keywords available for shopping CPC calculation")

    suggested_low_list = []
    suggested_high_list = []
    suggested_mid_list = []
    comp_norm_list = []
    for _, row in df_top.iterrows():
        comp_norm = normalize_competition(row.get("competition", None))
        low, high, mid = compute_suggested_cpc_range(row["top_of_page_bid_low"], row["top_of_page_bid_high"], comp_norm)
        suggested_low_list.append(low)
        suggested_high_list.append(high)
        suggested_mid_list.append(mid)
        comp_norm_list.append(comp_norm)

    df_top = df_top.assign(
        suggested_cpc_low=suggested_low_list,
        suggested_cpc_high=suggested_high_list,
        suggested_cpc_mid=suggested_mid_list,
        competition_norm=comp_norm_list
    )

    target_cpc_val = None
    if target_cpa is not None:
        try:
            target_cpa_f = float(target_cpa)
            target_cpc_val = round(target_cpa_f * conversion_rate, 2)
        except Exception:
            target_cpc_val = None

    allocations = allocate_budget(df_top, shopping_budget)
    df_top = df_top.assign(allocated_budget=allocations.values)

    est_clicks = []
    est_conversions = []
    for _, row in df_top.iterrows():
        mid = float(row.get("suggested_cpc_mid", 0.0)) or 0.0
        allocated = float(row.get("allocated_budget", 0.0)) or 0.0
        if mid > 0 and allocated > 0:
            clicks = allocated / mid
        else:
            clicks = 0.0
        conversions = clicks * conversion_rate
        est_clicks.append(round(clicks, 1))
        est_conversions.append(round(conversions, 2))

    df_top = df_top.assign(est_clicks=est_clicks, est_conversions=est_conversions)
    df_top["target_cpc"] = target_cpc_val

    out_cols = [
        "keyword",
        "avg_monthly_searches",
        "score",
        "top_of_page_bid_low",
        "top_of_page_bid_high",
        "competition",
        "competition_norm",
        "suggested_cpc_low",
        "suggested_cpc_high",
        "suggested_cpc_mid",
        "target_cpc",
        "allocated_budget",
        "est_clicks",
        "est_conversions",
    ]

    OUTPUT_SHOPPING_FILE.parent.mkdir(parents=True, exist_ok=True)
    df_top.to_csv(OUTPUT_SHOPPING_FILE, columns=out_cols, index=False)

if __name__ == "__main__":
    main()

import os
import json
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv
from typing import List

# LangChain imports
from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.chains import LLMChain
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field

# -----------------------------
# Load environment variables
# -----------------------------
load_dotenv()
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
if not OPENAI_API_KEY:
    raise EnvironmentError("OPENAI_API_KEY is not set in .env")

# -----------------------------
# Constants
# -----------------------------
MODEL_NAME = "gpt-4o-mini"   # fixed for assignment
TEMPERATURE = 0.2            # fixed for consistent output
BATCH_SIZE = 50              # how many keywords per LLM request

# -----------------------------
# Paths
# -----------------------------
ROOT_DIR = Path(__file__).parent.parent
SCORED_KEYWORDS_FILE = ROOT_DIR / "data" / "scored_keywords.csv"
OUTPUT_AD_GROUPS_FILE = ROOT_DIR / "outputs" / "ad_groups.csv"
VALIDATED_INPUTS_FILE = ROOT_DIR / "data" / "inputs_validated.json"

# -----------------------------
# Pydantic Models for Parsing
# -----------------------------
class KeywordClassification(BaseModel):
    keyword: str = Field(..., description="The keyword being classified")
    ad_group: str = Field(..., description="One of: Brand Terms, Category Terms, Competitor Terms, Location-based Queries, Long-tail Informational Queries")
    match_type: str = Field(..., description="One of: Exact, Phrase, Broad Modified")
    rationale: str = Field(..., description="Short reasoning for this classification")

class KeywordClassificationList(BaseModel):
    items: List[KeywordClassification]

parser = PydanticOutputParser(pydantic_object=KeywordClassificationList)

# -----------------------------
# Utility Functions
# -----------------------------
def load_inputs():
    if not VALIDATED_INPUTS_FILE.exists():
        raise FileNotFoundError(f"Missing validated inputs at {VALIDATED_INPUTS_FILE}")
    return json.loads(VALIDATED_INPUTS_FILE.read_text(encoding="utf-8"))

def load_scored_keywords():
    if not SCORED_KEYWORDS_FILE.exists():
        raise FileNotFoundError(f"Missing file: {SCORED_KEYWORDS_FILE}")
    df = pd.read_csv(SCORED_KEYWORDS_FILE)
    if "keyword" not in df.columns:
        raise ValueError("scored_keywords.csv must contain a 'keyword' column")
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

def compute_suggested_cpc(bid_low, bid_high, comp_norm):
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

    if suggested_low == 0 and suggested_high == 0:
        return 0.0, 0.0

    return round(min(suggested_low, suggested_high), 2), round(max(suggested_low, suggested_high), 2)

def chunk_list(lst, n):
    for i in range(0, len(lst), n):
        yield lst[i:i+n]

# -----------------------------
# LangChain LLMChain
# -----------------------------
def create_llm_chain():
    llm = ChatOpenAI(
        model=MODEL_NAME,
        temperature=TEMPERATURE,
        openai_api_key=OPENAI_API_KEY
    )
    prompt_template = ChatPromptTemplate.from_template(
        """
You are a keyword categorization assistant for creating Google Search ad groups.

Given a JSON array of keyword objects (each with 'keyword' and 'score'),
return ONLY a valid JSON object that matches this schema:
{format_instructions}

Schema rules:
- ad_group: One of "Brand Terms", "Category Terms", "Competitor Terms", "Location-based Queries", "Long-tail Informational Queries"
- match_type: One of "Exact", "Phrase", "Broad Modified"
- rationale: Short sentence explaining why.

Inputs:
brand_name: {brand_name}
service_locations: {locations}
keywords_json: {keywords_json}
"""
    )
    return LLMChain(llm=llm, prompt=prompt_template)

# -----------------------------
# Main Step 5 Execution
# -----------------------------
def main():
    inputs = load_inputs()
    brand_url = inputs.get("brand_url", "")
    brand_name = brand_url.split("//")[-1].split("/")[0].split(".")[0] if brand_url else ""
    locations = inputs.get("service_locations", []) or []

    df = load_scored_keywords()

    bid_low_col = "top_of_page_bid_low" if "top_of_page_bid_low" in df.columns else None
    bid_high_col = "top_of_page_bid_high" if "top_of_page_bid_high" in df.columns else None

    keywords_for_llm = list(zip(df["keyword"].astype(str).tolist(), df.get("score", pd.Series([0]*len(df))).tolist()))

    chain = create_llm_chain()
    results_map = {}

    for batch in chunk_list(keywords_for_llm, BATCH_SIZE):
        keywords_payload = [{"keyword": kw, "score": float(score)} for kw, score in batch]
        keywords_json = json.dumps(keywords_payload, ensure_ascii=False)

        response = chain.run(
            brand_name=brand_name,
            locations=", ".join(locations),
            keywords_json=keywords_json,
            format_instructions=parser.get_format_instructions()
        )

        try:
            parsed_obj = parser.parse(response)
        except Exception as e:
            raise ValueError(f"Failed to parse LLM output: {response}\nError: {str(e)}")

        for item in parsed_obj.items:
            results_map[item.keyword.strip().lower()] = item

    out_rows = []
    for _, row in df.iterrows():
        kw = str(row["keyword"]).strip()
        key_l = kw.lower()
        score = row.get("score", 0.0)
        bid_low = row.get("top_of_page_bid_low", 0.0) if bid_low_col else 0.0
        bid_high = row.get("top_of_page_bid_high", bid_low) if bid_high_col else bid_low
        comp_norm = normalize_competition(row.get("competition", None))
        suggested_low, suggested_high = compute_suggested_cpc(bid_low, bid_high, comp_norm)

        if key_l in results_map:
            ad_group = results_map[key_l].ad_group
            match_type = results_map[key_l].match_type
            rationale = results_map[key_l].rationale
        else:
            ad_group, match_type, rationale = "Category Terms", "Phrase", "Default fallback"

        out_rows.append({
            "ad_group": ad_group,
            "keyword": kw,
            "match_type": match_type,
            "suggested_cpc_low": suggested_low,
            "suggested_cpc_high": suggested_high,
            "score": score,
            "rationale": rationale
        })

    out_df = pd.DataFrame(out_rows)
    OUTPUT_AD_GROUPS_FILE.parent.mkdir(parents=True, exist_ok=True)
    out_df.to_csv(OUTPUT_AD_GROUPS_FILE, index=False)

if __name__ == "__main__":
    main()

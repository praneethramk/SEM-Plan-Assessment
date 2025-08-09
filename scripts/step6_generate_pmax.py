import os
import json
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv
from typing import List, Dict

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
MODEL_NAME = "gpt-4o-mini"
TEMPERATURE = 0.2
TOP_PERCENT = 0.3  # top 30% keywords by score

# -----------------------------
# Paths
# -----------------------------
ROOT_DIR = Path(__file__).parent.parent
SCORED_KEYWORDS_FILE = ROOT_DIR / "data" / "scored_keywords.csv"
OUTPUT_PMAX_FILE = ROOT_DIR / "outputs" / "pmax_themes.json"
VALIDATED_INPUTS_FILE = ROOT_DIR / "data" / "inputs_validated.json"

# -----------------------------
# Pydantic Models
# -----------------------------
class PMaxThemes(BaseModel):
    product_category: List[str] = Field(..., description="Themes based on product categories")
    use_case: List[str] = Field(..., description="Themes based on use-cases or problems solved")
    demographic: List[str] = Field(..., description="Themes targeting specific demographics")
    seasonal: List[str] = Field(..., description="Themes for seasonal or event-based campaigns")

parser = PydanticOutputParser(pydantic_object=PMaxThemes)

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
    if "keyword" not in df.columns or "score" not in df.columns:
        raise ValueError("scored_keywords.csv must contain 'keyword' and 'score' columns")
    return df

# -----------------------------
# Create LLM Chain
# -----------------------------
def create_llm_chain():
    llm = ChatOpenAI(
        model=MODEL_NAME,
        temperature=TEMPERATURE,
        openai_api_key=OPENAI_API_KEY
    )
    prompt_template = ChatPromptTemplate.from_template(
        """
You are a marketing strategist. Based on the high-performing keywords provided,
create structured Performance Max campaign themes in JSON format that match this schema:
{format_instructions}

Rules:
- Use only the given keywords to derive themes.
- Do not invent products or services not hinted at by keywords.
- Group keywords logically into:
  - Product Category
  - Use-case
  - Demographic
  - Seasonal/Event-based
- Each list must have between 2 and 5 items (inclusive). If fewer than 2 are supportable, omit that list entirely.

Inputs:
brand_name: {brand_name}
service_locations: {locations}
top_keywords: {keywords_json}
"""
    )
    return LLMChain(llm=llm, prompt=prompt_template)

# -----------------------------
# Main Step 6 Execution
# -----------------------------
def main():
    inputs = load_inputs()
    brand_url = inputs.get("brand_url", "")
    brand_name = brand_url.split("//")[-1].split("/")[0].split(".")[0] if brand_url else ""
    locations = inputs.get("service_locations", []) or []

    df = load_scored_keywords()
    df_sorted = df.sort_values(by="score", ascending=False)
    top_n = int(len(df_sorted) * TOP_PERCENT)
    top_keywords = df_sorted.head(max(1, top_n))["keyword"].tolist()

    chain = create_llm_chain()
    keywords_json = json.dumps(top_keywords, ensure_ascii=False)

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

    OUTPUT_PMAX_FILE.parent.mkdir(parents=True, exist_ok=True)
    with open(OUTPUT_PMAX_FILE, "w", encoding="utf-8") as f:
        json.dump(parsed_obj.dict(), f, indent=2, ensure_ascii=False)

if __name__ == "__main__":
    main()
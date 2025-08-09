import os
import pandas as pd
import requests
from bs4 import BeautifulSoup
from pathlib import Path
from dotenv import load_dotenv
import yaml

from langchain_openai import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from langchain.chains import LLMChain

load_dotenv()

# Paths
CONFIG_FILE = Path(__file__).parent.parent / "inputs" / "config.yaml"
KEYWORDS_BRAND_FILE = Path(__file__).parent.parent / "data" / "keywords_brand.csv"
KEYWORDS_COMPETITOR_FILE = Path(__file__).parent.parent / "data" / "keywords_competitor.csv"

# Load API Key
if not os.getenv("OPENAI_API_KEY"):
    raise EnvironmentError("OPENAI_API_KEY is not set in the .env file")

# LLM setup
llm = ChatOpenAI(model="gpt-4o-mini", temperature=0.7)

keyword_prompt = ChatPromptTemplate.from_template("""
You are a keyword research assistant.
Given the following website content or seed keywords for {brand_url},
generate 20 relevant, high-intent search keywords a potential customer might use.
One keyword per line, no numbering, no extra formatting.
Website/Seed Content:
{site_text}
""")

keyword_chain = LLMChain(llm=llm, prompt=keyword_prompt)

def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)

def scrape_site_text(url: str) -> str:
    """Try to scrape visible text from a website."""
    try:
        resp = requests.get(url, timeout=15, verify=False, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"
        })
        resp.raise_for_status()
    except Exception as e:
        raise RuntimeError(f"Failed to fetch {url}: {e}")

    soup = BeautifulSoup(resp.text, "html.parser")

    # Remove scripts/styles
    for script in soup(["script", "style", "noscript"]):
        script.extract()

    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    return " ".join(lines[:2000])  # token limit

def expand_keywords_with_llm(content: str, brand_url: str) -> list:
    result = keyword_chain.run(site_text=content, brand_url=brand_url)
    return [kw.strip() for kw in result.split("\n") if kw.strip()]

def save_keywords(keywords: list, file_path: Path):
    df = pd.DataFrame({"keyword": sorted(set(keywords))})
    file_path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(file_path, index=False)
    print(f"[INFO] Saved {len(df)} keywords to {file_path}")

if __name__ == "__main__":
    config = load_config()
    brand_url = config["brand_url"]
    competitor_url = config["competitor_url"]

    # BRAND
    try:
        brand_text = scrape_site_text(brand_url)
        print(f"[INFO] Scraped text from {brand_url}")
    except RuntimeError as e:
        print(f"[WARN] {e} — Using seed keywords from config.yaml instead.")
        brand_text = "\n".join(config.get("seed_keywords", {}).get("brand", []))

    # COMPETITOR
    try:
        competitor_text = scrape_site_text(competitor_url)
        print(f"[INFO] Scraped text from {competitor_url}")
    except RuntimeError as e:
        print(f"[WARN] {e} — Using seed keywords from config.yaml instead.")
        competitor_text = "\n".join(config.get("seed_keywords", {}).get("competitor", []))

    # Generate keywords
    brand_keywords = expand_keywords_with_llm(brand_text, brand_url)
    competitor_keywords = expand_keywords_with_llm(competitor_text, competitor_url)

    # Save
    save_keywords(brand_keywords, KEYWORDS_BRAND_FILE)
    save_keywords(competitor_keywords, KEYWORDS_COMPETITOR_FILE)

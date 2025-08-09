## Prerequisites

- Python **3.9+**
- OpenAI API key (GPT-4o-mini or similar)
- Internet connection (for scraping & API calls)

---

## Input Configuration

All inputs are defined in **`inputs/config.yaml`**.

**Example:**
brand_url: <brand_url>
competitor_url: <competitor_url>

service_locations:
  - <location_1>
  - <location_2>
  - <location_3>

budgets:
  shopping: <amount>
  search: <amount>
  pmax: <amount>

conversion_rate: <rate>
shopping_items_count: <count>
target_cpa: <cpa>

# Optional fallback keywords (used if scraping fails)
seed_keywords:
  brand:
    - <seed_keyword_1>
    - <seed_keyword_2>
    - <seed_keyword_3>
    - <seed_keyword_4>
    - <seed_keyword_5>
  competitor:
    - <seed_keyword_1>
    - <seed_keyword_2>
    - <seed_keyword_3>
    - <seed_keyword_4>
    - <seed_keyword_5>
````

---

## Output Files

The pipeline produces the following outputs in the **`data/`** folder:

| File                      | Description                                    |
| ------------------------- | ---------------------------------------------- |
| `keywords_brand.csv`      | List of expanded brand-related keywords        |
| `keywords_competitor.csv` | List of expanded competitor-related keywords   |
| `ad_groups.csv`           | Categorized ad group keywords with CPC ranges  |
| `pmax_themes.json`        | Themes for PMAX campaigns                      |
| `shopping_cpc.csv`        | CPC allocation & estimated conversions         |
| `inputs_validated.json`   | Processed and validated version of your config |

---

##  How to Run

1 **Create and activate virtual environment**

python -m venv venv
source venv/bin/activate  # Mac/Linux
venv\Scripts\activate     # Windows

2 **Install dependencies**

pip install -r requirements.txt

3 **Set your OpenAI API key**
Create a `.env` file in the project root:

OPENAI_API_KEY=your_api_key_here

4 **Edit inputs**
Modify **`inputs/config.yaml`** with your brand & competitor details.

5 **Run the pipeline**

python scripts/run_all.py

## How It Works

1. **Step 1 – Collect Inputs**
   Reads `config.yaml`, validates fields, saves as `inputs_validated.json`.

2. **Step 2 – Keyword Discovery**

   * Attempts to scrape `brand_url` and `competitor_url`.
   * If blocked (403, SSL error, etc.), uses `seed_keywords` from config.
   * Expands keywords using OpenAI GPT model.

3. **Step 3 – Ad Grouping**
   Categorizes keywords into **Brand Terms, Category Terms, Long-tail Queries, Location-based Queries**.

4. **Step 4 – PMAX Themes**
   Generates campaign theme groups for Performance Max.

5. **Step 5 – Shopping CPC Allocation**
   Estimates CPC budgets & expected conversions.

## Verification

After running, check:

* `keywords_brand.csv` and `keywords_competitor.csv` have **non-empty, relevant keywords**.
* `ad_groups.csv` groups make logical sense.
* `shopping_cpc.csv` contains budget allocation and estimated clicks/conversions.

## Notes
* Some websites block scraping — in that case, **seed\_keywords** are crucial.
* If you want richer scraping, you can integrate APIs like ScraperAPI or Playwright.
* Ensure your **OpenAI API key** has enough quota to run.
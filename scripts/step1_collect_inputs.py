import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Constants
INPUTS_FILE = Path(__file__).parent.parent / "inputs" / "inputs.json"
VALIDATED_FILE = Path(__file__).parent.parent / "data" / "inputs_validated.json"

# Required fields for inputs.json
REQUIRED_FIELDS = [
    "brand_url",
    "competitor_url",
    "service_locations",
    "budgets",
    "conversion_rate"
]
REQUIRED_BUDGET_KEYS = ["shopping", "search", "pmax"]

def load_inputs(file_path: Path) -> dict:
    """Load and return the inputs.json as a dict."""
    if not file_path.exists():
        raise FileNotFoundError(f"Missing {file_path}. Please create it first.")
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)

def validate_inputs(inputs: dict) -> dict:
    """Validate the required fields and budget keys."""
    # Check top-level required fields
    for field in REQUIRED_FIELDS:
        if field not in inputs:
            raise ValueError(f"Missing required field in inputs.json: {field}")

    # Check budgets
    budgets = inputs.get("budgets", {})
    for bkey in REQUIRED_BUDGET_KEYS:
        if bkey not in budgets:
            raise ValueError(f"Missing budget key in 'budgets': {bkey}")
        if not isinstance(budgets[bkey], (int, float)):
            raise ValueError(f"Budget value for '{bkey}' must be numeric")

    # Check conversion_rate
    cr = inputs["conversion_rate"]
    if not isinstance(cr, (int, float)) or cr <= 0:
        raise ValueError("conversion_rate must be a positive number")

    return inputs

def check_env_vars():
    """Check for required API keys in environment variables."""
    openai_key = os.getenv("OPENAI_API_KEY")
    if not openai_key:
        raise EnvironmentError("Missing OPENAI_API_KEY in .env file")


    # Future possible keys (optional integrations)
    if os.getenv("GOOGLE_ADS_API_KEY"):
        print("Google Ads API key found (will use for keyword automation).")
    if os.getenv("SERP_API_KEY"):
        print("SERP API key found (can be used for SERP scraping).")

def save_validated(inputs: dict, out_path: Path):
    """Save validated inputs to a new file."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(inputs, f, indent=2)
    print(f"Validated inputs saved to {out_path}")

if __name__ == "__main__":
    try:
        inputs_data = load_inputs(INPUTS_FILE)

        validated_data = validate_inputs(inputs_data)

        check_env_vars()

        save_validated(validated_data, VALIDATED_FILE)

    except Exception as e:
        print(f" Error: {e}")

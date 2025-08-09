import subprocess
import sys
from pathlib import Path

# Root of the project
ROOT_DIR = Path(__file__).parent.parent
SCRIPTS_DIR = ROOT_DIR / "scripts"

# Steps to run in sequence
STEPS = [
    "step1_collect_inputs.py",
    "step2_keyword_discovery.py",
    "step3_filter_keywords.py",
    "step4_score_keywords.py",
    "step5_group_adgroups.py",
    "step6_generate_pmax.py",
    "step7_calculate_cpc.py",
]

def run_step(step_file):
    """Run a single step script as a subprocess."""
    script_path = SCRIPTS_DIR / step_file
    if not script_path.exists():
        print(f"[ERROR] Step script not found: {script_path}")
        sys.exit(1)

    print(f"\n[INFO] Running: {step_file}")
    try:
        subprocess.run([sys.executable, str(script_path)], check=True)
    except subprocess.CalledProcessError as e:
        print(f"[ERROR] Step {step_file} failed with exit code {e.returncode}")
        sys.exit(1)

def main():
    print("[INFO] Starting SEM Plan Pipeline...")
    for step in STEPS:
        run_step(step)
    print("\n[INFO] All steps completed successfully.")
    print(f"[INFO] Outputs available in: {ROOT_DIR / 'outputs'}")

if __name__ == "__main__":
    main()

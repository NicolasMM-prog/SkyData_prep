import os
import duckdb
from pathlib import Path

# --- Configuration ---
PROJECT_ROOT = Path(os.environ.get("VSC_SCRATCH", "./scratch"))
MODEL_NAME = "Qwen-Qwen2-VL-7B-Instruct" # Or the 72B safe name
DB_PATH = PROJECT_ROOT / "results" / f"{MODEL_NAME}_cloudiness_results.duckdb"

print(f"--- Analyzing failures in: {DB_PATH} ---")

try:
    with duckdb.connect(database=str(DB_PATH), read_only=True) as conn:
        # Query for all rows where the index is NULL
        failed_rows = conn.execute("""
            SELECT image_path 
            FROM cloudiness_results 
            WHERE cloudiness_index IS NULL;
        """).fetchall()

    if not failed_rows:
        print("No failed images found. Congratulations!")
    else:
        print(f"Found {len(failed_rows)} images with 'N/A' responses.")
        print("You can copy these paths and use 'scp' to download them for inspection.")
        print("-" * 30)
        for row in failed_rows:
            print(row[0]) # Print the image path

except Exception as e:
    print(f"An error occurred: {e}")
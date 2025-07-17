import duckdb
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# --- Configuration ---
PROJECT_ROOT = Path("/lustre1/scratch/376/vsc37618")
SAFE_MODEL_NAME = "Qwen-Qwen2-VL-7B-Instruct"
DB_PATH = PROJECT_ROOT / f"{SAFE_MODEL_NAME}_cloudiness_results.duckdb"
OUTPUT_PLOT_PATH = PROJECT_ROOT / "cloudiness_histogram.png"

print(f"Connecting to database: {DB_PATH}")

# Connect to DuckDB and load the entire table into a Pandas DataFrame
# DuckDB and Pandas are highly optimized for this.
with duckdb.connect(database=str(DB_PATH), read_only=True) as conn:
    df = conn.execute("SELECT * FROM cloudiness_results;").fetchdf()

print("Successfully loaded data into Pandas DataFrame.")
print("\n--- Basic Statistics ---")
# Use the powerful .describe() method to get summary stats
print(df['cloudiness_index'].describe())

print("\n--- Generating Histogram ---")
# Use Matplotlib to create a histogram of the cloudiness values
plt.figure(figsize=(10, 6))
df['cloudiness_index'].hist(bins=20, edgecolor='black')
plt.title('Distribution of Cloudiness Index')
plt.xlabel('Cloudiness Index (0-100)')
plt.ylabel('Number of Images')
plt.grid(axis='y', alpha=0.75)

# Save the plot to a file on the scratch space
plt.savefig(OUTPUT_PLOT_PATH)
print(f"Histogram saved to: {OUTPUT_PLOT_PATH}")
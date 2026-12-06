import os
import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
from pathlib import Path

# ==============================================================================
#                      --- Configuration ---
# ==============================================================================

# Base directory of the inference results (override with the RESULTS_DIR environment variable).
output_dir = Path(os.environ.get("RESULTS_DIR", "data/test_output/results/Benasd-Qwen2.5-VL-72B-Instruct-AWQ"))

# The full, absolute path to your local DuckDB file.
db_path_windows = output_dir / "Benasd-Qwen2.5-VL-72B-Instruct-AWQ_cloudiness_results.duckdb"

# --- Define output paths for all three plots ---
# 1. The simple time-series plot (data points only)
plot_path_simple_timeseries = output_dir / "plots" / "cloudiness_timeseries_simple.png"

# 2. The combined time-series plot (data points + average)
plot_path_combined_timeseries = output_dir / "plots" / "cloudiness_timeseries_with_average.png"

# 3. The histogram of the data distribution
plot_path_histogram = output_dir / "plots" / "cloudiness_histogram.png"


# ==============================================================================
#                         --- Analysis Script ---
# ==============================================================================

print(f"--- Analyzing Database File ---")
print(f"Path: {db_path_windows}")

# Ensure the 'plots' subdirectory exists
(output_dir / "plots").mkdir(exist_ok=True)

try:
    # Connect to the local DuckDB file in read-only mode
    with duckdb.connect(database=str(db_path_windows), read_only=True) as conn:
        # We add a WHERE clause to filter out any NULL values from failed runs
        df = conn.execute("SELECT * FROM cloudiness_results WHERE cloudiness_index IS NOT NULL;").fetchdf()

    if df.empty:
        print("\nNo valid data found in the table. Exiting.")
    else:
        print(f"\nSuccessfully loaded {len(df)} valid rows.")

        # --- Step 1: Data Preparation ---
        print("Preparing data for time-series analysis...")
        df['timestamp'] = pd.to_datetime(df['unique_id'], format='%Y%m%d_%H_%M')
        df.set_index('timestamp', inplace=True)
        df.sort_index(inplace=True)
        
        # --- Step 2: Calculate the 15-Minute Average ---
        print("Calculating 15-minute average...")
        df_15min_avg = df['cloudiness_index'].resample('15T').mean()

        # ======================================================================
        # --- Plot 1: Simple Time-Series (Data Points Only) ---
        # ======================================================================
        print("Generating simple time-series plot...")
        fig1, ax1 = plt.subplots(figsize=(20, 9))
        
        ax1.plot(df.index, df['cloudiness_index'], marker='o', linestyle='-', markersize=3, color='dodgerblue', label='Individual Data Points')
        
        ax1.set_title('Cloudiness Index Over Time', fontsize=18)
        ax1.set_xlabel('Date and Time', fontsize=14)
        ax1.set_ylabel('Predicted Cloudiness (0-100)', fontsize=14)
        ax1.set_ylim(0, 100)
        ax1.legend(fontsize=12)
        ax1.grid(True, which='both', linestyle='--', linewidth=0.5)
        ax1.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        fig1.autofmt_xdate()
        plt.tight_layout()
        plt.savefig(plot_path_simple_timeseries, dpi=150)
        print(f"  > Saved to: {plot_path_simple_timeseries}")
        plt.close(fig1) # Close the figure to free up memory

        # ======================================================================
        # --- Plot 2: Combined Time-Series (Data Points + Average) ---
        # ======================================================================
        print("Generating combined time-series plot...")
        fig2, ax2 = plt.subplots(figsize=(20, 9))
        
        ax2.plot(df.index, df['cloudiness_index'], marker='o', linestyle='-', markersize=2, color='lightblue', alpha=0.7, label='Individual Data Points')
        ax2.plot(df_15min_avg.index, df_15min_avg, linestyle='-', linewidth=2.5, color='orangered', label='15-Minute Average')
        
        ax2.set_title('Cloudiness Index Over Time with 15-Minute Average', fontsize=18)
        ax2.set_xlabel('Date and Time', fontsize=14)
        ax2.set_ylabel('Predicted Cloudiness (0-100)', fontsize=14)
        ax2.set_ylim(0, 100)
        ax2.legend(fontsize=12)
        ax2.grid(True, which='both', linestyle='--', linewidth=0.5)
        ax2.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        fig2.autofmt_xdate()
        plt.tight_layout()
        plt.savefig(plot_path_combined_timeseries, dpi=150)
        print(f"  > Saved to: {plot_path_combined_timeseries}")
        plt.close(fig2)

        # ======================================================================
        # --- Plot 3: Histogram of Data Distribution ---
        # ======================================================================
        print("Generating histogram...")
        fig3, ax3 = plt.subplots(figsize=(12, 7))
        
        ax3.hist(df['cloudiness_index'], bins=25, edgecolor='black', color='mediumseagreen')
        
        ax3.set_title('Distribution of Predicted Cloudiness Index', fontsize=16)
        ax3.set_xlabel('Cloudiness Index Bins', fontsize=12)
        ax3.set_ylabel('Number of Images (Frequency)', fontsize=12)
        ax3.grid(axis='y', alpha=0.75)
        plt.tight_layout()
        plt.savefig(plot_path_histogram, dpi=150)
        print(f"  > Saved to: {plot_path_histogram}")
        plt.close(fig3)

        print("\n✅ All plots generated successfully.")

except Exception as e:
    print(f"\nAn error occurred: {e}")
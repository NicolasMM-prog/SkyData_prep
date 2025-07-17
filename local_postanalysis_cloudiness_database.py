import duckdb
import pandas as pd
import matplotlib.pyplot as plt

# ==============================================================================
#                      --- Configuration ---
# ==============================================================================

# Define the full, absolute path to your local DuckDB file on Windows.
# Using a raw string (the r"..." before the quote) is the best practice for
# Windows paths in Python, as it prevents the backslashes from being
# misinterpreted as escape characters.
db_path_windows = r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output\Qwen-Qwen2-VL-7B-Instruct_cloudiness_results.duckdb"

# Define where you want to save the output plot. We'll save it in the same directory.
output_plot_path = r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output\cloudiness_histogram.png"

# ==============================================================================
#                         --- Analysis Script ---
# ==============================================================================

print(f"--- Analyzing Database File ---")
print(f"Path: {db_path_windows}")

try:
    # Connect to the local DuckDB file in read-only mode
    with duckdb.connect(database=db_path_windows, read_only=True) as conn:
        # Use DuckDB's highly optimized feature to load an entire table
        # directly into a Pandas DataFrame.
        df = conn.execute("SELECT * FROM cloudiness_results;").fetchdf()

    # Check if any data was loaded
    if df.empty:
        print("\nNo data found in the 'cloudiness_results' table. Exiting.")
    else:
        print(f"\nSuccessfully loaded {len(df)} rows into a Pandas DataFrame.")

        # --- Perform Analysis with Pandas ---

        # 1. Show a sample of the data
        print("\n--- Data Sample (first 5 rows) ---")
        print(df.head())

        # 2. Calculate and display summary statistics for the numerical column
        print("\n--- Basic Statistics for 'cloudiness_index' ---")
        # The .describe() method is a powerful one-liner for summary stats
        print(df['cloudiness_index'].describe())
        
        # --- Generate Visualization with Matplotlib ---

        print("\n--- Generating Histogram ---")
        # Create a new plot figure
        plt.figure(figsize=(12, 7))

        # Create a histogram of the cloudiness values
        df['cloudiness_index'].hist(bins=25, edgecolor='black')

        # Add titles and labels for clarity
        plt.title('Distribution of Predicted Cloudiness Index', fontsize=16)
        plt.xlabel('Cloudiness Index (0-100)', fontsize=12)
        plt.ylabel('Number of Images', fontsize=12)
        plt.grid(axis='y', alpha=0.75)
        plt.tight_layout() # Adjusts plot to prevent labels from overlapping

        # Save the plot to the specified output path
        plt.savefig(output_plot_path)

        print(f"\nHistogram plot saved successfully to:")
        print(output_plot_path)
        print("\nYou can now open this image file to view the plot.")

except Exception as e:
    print(f"\nAn error occurred: {e}")
    print("Please ensure the file path is correct and the database is not corrupted.")
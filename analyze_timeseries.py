import duckdb
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.dates as mdates

# ==============================================================================
#                      --- Configuration ---
# ==============================================================================

# The full, absolute path to your local DuckDB file on Windows.
db_path_windows = r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output\Qwen-Qwen2-VL-7B-Instruct_cloudiness_results.duckdb"

# Define where you want to save the new combined plot.
output_plot_path = r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output\cloudiness_timeseries_with_average.png"

# ==============================================================================
#                         --- Analysis Script ---
# ==============================================================================

print(f"--- Analyzing Database File for Combined Plot ---")
print(f"Path: {db_path_windows}")

try:
    # Connect to the local DuckDB file in read-only mode
    with duckdb.connect(database=db_path_windows, read_only=True) as conn:
        df = conn.execute("SELECT * FROM cloudiness_results;").fetchdf()

    if df.empty:
        print("\nNo data found in the table. Exiting.")
    else:
        print(f"\nSuccessfully loaded {len(df)} rows.")

        # --- Step 1: Data Preparation ---
        print("Preparing data for time-series analysis...")
        
        # Convert the 'unique_id' string to a proper datetime object.
        df['timestamp'] = pd.to_datetime(df['unique_id'], format='%Y%m%d_%H_%M')
        
        # IMPORTANT: Set the new 'timestamp' column as the DataFrame's index.
        # This is required for Pandas' time-series functions like resample().
        df.set_index('timestamp', inplace=True)
        
        # Sort the data by time to ensure plots are drawn correctly.
        df.sort_index(inplace=True)
        
        # --- Step 2: Calculate the 15-Minute Average ---
        print("Calculating 15-minute average...")
        
        # The resample() method groups the data into time bins.
        # '15T' stands for a 15-minute frequency.
        # .mean() calculates the average cloudiness_index for each bin.
        # We also handle potential NaN values if a 15-minute bin has no data.
        df_15min_avg = df['cloudiness_index'].resample('15T').mean()

        # --- Step 3: Generate the Combined Plot ---
        print("Generating combined time-series plot...")
        
        # Create a wider plot figure
        fig, ax = plt.subplots(figsize=(20, 9))

        # PLOT 1: The individual data points
        # We plot this first, in a lighter color with small markers,
        # so it acts as the background context.
        ax.plot(df.index, df['cloudiness_index'],
                marker='o',
                linestyle='-',
                markersize=2,
                color='lightblue',
                alpha=0.7,  # Make it slightly transparent
                label='Individual Data Points')

        # PLOT 2: The 15-minute average line
        # We plot this second, with a stronger color and thicker line,
        # to clearly show the trend.
        ax.plot(df_15min_avg.index, df_15min_avg,
                marker='', # No markers for the trend line
                linestyle='-',
                linewidth=2.5,
                color='orangered',
                label='15-Minute Average')

        # --- Step 4: Formatting and Styling ---
        
        # Add titles and labels
        ax.set_title('Cloudiness Index Over Time: 15-Minute Average', fontsize=18)
        ax.set_xlabel('Date and Time', fontsize=14)
        ax.set_ylabel('Predicted Cloudiness', fontsize=14)
        
        # Set y-axis limits to be a clean 0-100 scale
        ax.set_ylim(0, 100)
        
        # Add a legend to identify the lines
        ax.legend(fontsize=12)
        ax.grid(True, which='both', linestyle='--', linewidth=0.5)

        # Improve the formatting of the date labels on the x-axis
        ax.xaxis.set_major_formatter(mdates.DateFormatter('%Y-%m-%d %H:%M'))
        fig.autofmt_xdate()

        plt.tight_layout()

        # Save the plot to a file
        plt.savefig(output_plot_path, dpi=150)

        print(f"\nCombined plot saved successfully to:")
        print(output_plot_path)

except Exception as e:
    print(f"\nAn error occurred: {e}")
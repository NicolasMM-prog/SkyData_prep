#!/bin/bash
# This script is run ONCE after the entire job array is done.

#=======================================================
# Slurm Script to aggregate all frame chunks into a single directory
#=======================================================
#SBATCH --clusters=wice
#SBATCH --job-name=aggregate_frames
#SBATCH --partition=batch  # Or any suitable partition
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1                 # Only needs one core
#SBATCH --mem=4G                          # Doesn't need much memory
#SBATCH --time=00:20:00                   # 20 minutes should be plenty
#SBATCH --account=lp_electa_ds_energy

#SBATCH --array=0-0                       # Single task for list generation
#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/output/aggregate_frames_%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/error/aggregate_frames_%A_%a.err

set -e # Exit immediately if a command exits with a non-zero status

# --- Configuration ---
FINAL_BASE_DIR="/lustre1/scratch/376/vsc37618/output_frames_random"
TEMP_DIRS_PATTERN="${FINAL_BASE_DIR}/tmp_chunk_*"
FINAL_OUTPUT_DIR="${FINAL_BASE_DIR}/images"

echo "--- Starting Aggregation Job ---"
echo "Final image destination: ${FINAL_OUTPUT_DIR}"

# --- 1. Ensure the final destination directory exists ---
mkdir -p "${FINAL_OUTPUT_DIR}"

# --- 2. Aggregate Images ---
echo "Aggregating images..."
# Using a glob to see if there's anything to move.
# This prevents rsync from failing if no tmp_chunk folders exist at all.
if compgen -G "${TEMP_DIRS_PATTERN}/images/" > /dev/null; then
    rsync -a --remove-source-files ${TEMP_DIRS_PATTERN}/images/ "${FINAL_OUTPUT_DIR}/"
else
    echo "No image directories found to aggregate."
fi

# --- 3. Aggregate Logs and CSVs (Robust Method) ---
echo "Aggregating log and CSV files..."

# --- Aggregate Error Logs ---
# FIX 1: Look for 'error_log.csv' as per your recent Python script change.
# FIX 2: Use a robust check to avoid errors if no log files exist.
error_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "error_log.csv"))
if [ ${#error_files[@]} -gt 0 ]; then
    echo "Found ${#error_files[@]} error logs. Aggregating..."
    # Take the header from the first file found.
    head -n 1 "${error_files[0]}" > "${FINAL_BASE_DIR}/master_error_log.csv"
    # Append the data (tail -n +2 skips the header) from all found files.
    find ${TEMP_DIRS_PATTERN} -type f -name "error_log.csv" -exec tail -n +2 {} + >> "${FINAL_BASE_DIR}/master_error_log.csv"
else
    echo "No error logs found to aggregate."
fi

# --- Aggregate Greyscale Reports ---
# FIX 3: Use the same robust check for greyscale reports.
greyscale_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv"))
if [ ${#greyscale_files[@]} -gt 0 ]; then
    echo "Found ${#greyscale_files[@]} greyscale reports. Aggregating..."
    # Take the header from the first file found.
    head -n 1 "${greyscale_files[0]}" > "${FINAL_BASE_DIR}/master_greyscale_report.csv"
    # Append the data from all found files.
    find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" -exec tail -n +2 {} + >> "${FINAL_BASE_DIR}/master_greyscale_report.csv"
else
    echo "No greyscale reports found to aggregate."
fi


# --- 4. Cleanup ---
# This command will now only be reached if the steps above complete successfully.
echo "Cleaning up empty temporary chunk directories..."
# Use a check here as well for maximum safety.
if compgen -d "${TEMP_DIRS_PATTERN}" > /dev/null; then
    rm -rf ${TEMP_DIRS_PATTERN}
else
    echo "No temporary directories found to clean up."
fi

echo "Aggregation complete."
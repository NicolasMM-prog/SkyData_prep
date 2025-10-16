#!/bin/bash
# This script is run ONCE after the entire job array is done.

#=======================================================
# Slurm Script to aggregate all frame chunks into a single directory
#=======================================================
#SBATCH --clusters=wice
#SBATCH --job-name=aggregate_frames
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=00:20:00
#SBATCH --account=lp_electa_ds_energy
#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/output/aggregate_frames_%A.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/error/aggregate_frames_%A.err

# --- SAFETY FIRST: Exit immediately if a command fails ---
set -e

# --- Configuration ---
FINAL_BASE_DIR="/lustre1/scratch/376/vsc37618/output_frames_random"
TEMP_DIRS_PATTERN="${FINAL_BASE_DIR}/tmp_chunk_*"
FINAL_OUTPUT_DIR="${FINAL_BASE_DIR}/images"

echo "--- Starting Aggregation Job ---"

# --- 1. Ensure the final destination directory exists ---
mkdir -p "${FINAL_OUTPUT_DIR}"

# --- 2. Aggregate Images ---
echo "Aggregating images..."
# Check if there are any source directories before running rsync to prevent errors.
if compgen -G "${TEMP_DIRS_PATTERN}/images/" > /dev/null; then
    rsync -a --remove-source-files ${TEMP_DIRS_PATTERN}/images/ "${FINAL_OUTPUT_DIR}/"
else
    echo "No image directories found to aggregate."
fi

# --- 3. Aggregate Logs and CSVs (Robust Method) ---
echo "Aggregating log and CSV files..."

# --- Aggregate Error Logs ---
# This robust method finds files, checks if any exist, then processes them.
# It will NOT fail if no error logs are found.
# NOTE: Update "error_log.csv" if you are still using "error_log.txt"
error_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "error_log.csv" 2>/dev/null || true))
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
# This uses the same robust method for greyscale reports.
greyscale_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" 2>/dev/null || true))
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
# This command will now be reached reliably.
echo "Cleaning up temporary chunk directories..."
# Check if there are any directories to remove before running rm.
if compgen -d "${TEMP_DIRS_PATTERN}" > /dev/null; then
    rm -rf ${TEMP_DIRS_PATTERN}
else
    echo "No temporary directories found to clean up."
fi

echo "Aggregation complete."
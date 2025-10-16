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
echo "Source Pattern: ${TEMP_DIRS_PATTERN}"
echo "Final Image Destination: ${FINAL_OUTPUT_DIR}"

# --- 1. Ensure the final destination directory exists ---
mkdir -p "${FINAL_OUTPUT_DIR}"

# --- 2. Aggregate Images ---
echo "Aggregating images..."
# Check if there are any image directories to move to prevent rsync from failing on an empty glob.
if compgen -G "${TEMP_DIRS_PATTERN}/images/" > /dev/null; then
    # With 'set -e', if this rsync fails, the script will HALT and the cleanup command will NOT run.
    rsync -a --remove-source-files ${TEMP_DIRS_PATTERN}/images/ "${FINAL_OUTPUT_DIR}/"
else
    echo "No image directories found to aggregate."
fi

# --- 3. Aggregate Logs (Text and CSV) ---
echo "Aggregating log files..."

# --- Aggregate Error Logs (Plain Text) ---
# This method finds all error.txt files and concatenates them.
# It will NOT fail if no error logs are found.
error_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "error_log.txt" 2>/dev/null || true))
if [ ${#error_files[@]} -gt 0 ]; then
    echo "Found ${#error_files[@]} error logs. Concatenating..."
    # Simply 'cat' all found files into the master log.
    cat "${error_files[@]}" > "${FINAL_BASE_DIR}/master_error_log.txt"
else
    echo "No error logs found to aggregate."
fi

# --- Aggregate Greyscale Reports (CSV) ---
# This method handles the CSV header correctly and is robust against no files being found.
greyscale_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" 2>/dev/null || true))
if [ ${#greyscale_files[@]} -gt 0 ]; then
    echo "Found ${#greyscale_files[@]} greyscale reports. Aggregating..."
    # Take the header from the first file found.
    head -n 1 "${greyscale_files[0]}" > "${FINAL_BASE_DIR}/master_greyscale_report.csv"
    # Append the data (tail -n +2 skips the header) from all found files.
    find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" -exec tail -n +2 {} + >> "${FINAL_BASE_DIR}/master_greyscale_report.csv"
else
    echo "No greyscale reports found to aggregate."
fi

# --- 4. Cleanup ---
# This command will now be reached reliably because the steps above are robust.
echo "Cleaning up temporary chunk directories..."
# Check if there are any directories to remove before running rm.
if compgen -d "${TEMP_DIRS_PATTERN}" > /dev/null; then
    rm -rf ${TEMP_DIRS_PATTERN}
else
    echo "No temporary directories found to clean up."
fi

echo "Aggregation complete."
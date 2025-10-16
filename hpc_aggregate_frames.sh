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

FINAL_BASE_DIR="/lustre1/scratch/376/vsc37618/output_frames_random"
TEMP_DIRS_PATTERN="${FINAL_BASE_DIR}/tmp_chunk_*"
FINAL_OUTPUT_DIR="${FINAL_BASE_DIR}/images"

echo "--- Starting Aggregation Job ---"

# --- 1. Aggregate Images ---
# This command is now more specific and safer. It looks for the 'images' subdirectory.
# The --remove-source-files flag will move the files, which is more efficient and
# helps with cleanup.
echo "Aggregating images..."
rsync -a --remove-source-files ${TEMP_DIRS_PATTERN}/images/ ${FINAL_OUTPUT_DIR}/

# --- 2. Aggregate Logs and CSVs ---
echo "Aggregating log and CSV files..."

# Use 'find' to robustly locate and concatenate all error logs.
# This will not fail if some chunks have no errors.
find ${TEMP_DIRS_PATTERN} -type f -name "error_log.txt" -exec cat {} + > "${FINAL_BASE_DIR}/master_error_log.txt"

# Use a two-step process for CSVs to handle the header correctly.
# First, find A header (any header) and write it to the master file.
find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" -print -quit | xargs head -n 1 > "${FINAL_BASE_DIR}/master_greyscale_report.csv"
# Then, find all CSVs and append their content (skipping their individual headers).
find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv" -exec tail -n +2 {} + >> "${FINAL_BASE_DIR}/master_greyscale_report.csv"

# --- 3. Cleanup ---
echo "Cleaning up empty temporary chunk directories..."
# The image directories were moved by rsync, now we just remove the empty shells.
rm -rf ${TEMP_DIRS_PATTERN}

echo "Aggregation complete."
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

# --- 1. Ensure the final destination directory exists ---
mkdir -p "${FINAL_OUTPUT_DIR}"

# --- 2. Aggregate Images ---
echo "Aggregating images..."
# Check if there are any image directories to move to prevent rsync from failing on an empty glob.
if compgen -G "${TEMP_DIRS_PATTERN}/images/" > /dev/null; then
    # With 'set -e', if this rsync fails, the script will HALT and the 'rm' command below will NOT run.
    rsync -a --remove-source-files ${TEMP_DIRS_PATTERN}/images/ "${FINAL_OUTPUT_DIR}/"
else
    echo "No image directories found to aggregate."
fi

# --- 3. Aggregate Logs and CSVs (Robust Method) ---
echo "Aggregating log and CSV files..."

# --- Aggregate Error Logs ---
# This method is safe and will not fail if no error logs exist.
error_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "error_log.txt"))
if [ ${#error_files[@]} -gt 0 ]; then
    echo "Found ${#error_files[@]} error logs. Aggregating..."
    # Concatenate all found files into the master log.
    cat "${error_files[@]}" > "${FINAL_BASE_DIR}/master_error_log.txt"
else
    echo "No error logs found to aggregate."
fi

# --- Aggregate Greyscale Reports ---
# This method is safe and handles the CSV header correctly without failing if no files exist.
greyscale_files=($(find ${TEMP_DIRS_PATTERN} -type f -name "greyscale_records.csv"))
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
# This command will now ONLY be reached if all previous steps have succeeded.
echo "Cleaning up temporary chunk directories..."
if compgen -d "${TEMP_DIRS_PATTERN}" > /dev/null; then
    rm -rf ${TEMP_DIRS_PATTERN}
else
    echo "No temporary directories found to clean up."
fi

echo "Aggregation complete."
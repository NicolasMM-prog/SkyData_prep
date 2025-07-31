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
#SBATCH --account=intro_vsc37618

#SBATCH --array=0-0                       # Single task for list generation
#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/output/aggregate_frames_%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/aggregate_frames/error/aggregate_frames_%A_%a.err

FINAL_OUTPUT_DIR="/lustre1/scratch/376/vsc37618/output_frames"
TEMP_DIRS_PATTERN="/lustre1/scratch/376/vsc37618/output_frames/tmp_chunk_*"

echo "Moving images from temporary directories to final destination..."
# rsync is perfect for this. It will merge the directory trees.
# The source pattern `${TEMP_DIRS_PATTERN}/images/` finds all the image directories.
rsync -a ${TEMP_DIRS_PATTERN}/ ${FINAL_OUTPUT_DIR}/

echo "Aggregating log files..."
# Concatenate all the individual log files into master logs
cat ${TEMP_DIRS_PATTERN}/*.log > ${FINAL_OUTPUT_DIR}/master_error_log.txt
cat ${TEMP_DIRS_PATTERN}/*.csv > ${FINAL_OUTPUT_DIR}/master_greyscale_report.csv

echo "Cleaning up temporary chunk directories..."
rm -rf ${TEMP_DIRS_PATTERN}

echo "Aggregation complete."
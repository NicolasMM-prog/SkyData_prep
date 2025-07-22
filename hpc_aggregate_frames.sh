#!/bin/bash
# This script is run ONCE after the entire job array is done.

FINAL_OUTPUT_DIR="/scratch/leuven/XXX/username/output_frames"
TEMP_DIRS_PATTERN="/scratch/leuven/XXX/username/output_frames/tmp_chunk_*"

echo "Moving images from temporary directories to final destination..."
# rsync is perfect for this. It will merge the directory trees.
# The source pattern `${TEMP_DIRS_PATTERN}/images/` finds all the image directories.
rsync -a ${TEMP_DIRS_PATTERN}/images/ ${FINAL_OUTPUT_DIR}/

echo "Aggregating log files..."
# Concatenate all the individual log files into master logs
cat ${TEMP_DIRS_PATTERN}/*.log > ${FINAL_OUTPUT_DIR}/master_error_log.txt
cat ${TEMP_DIRS_PATTERN}/*.csv > ${FINAL_OUTPUT_DIR}/master_greyscale_report.csv

echo "Cleaning up temporary chunk directories..."
rm -rf ${TEMP_DIRS_PATTERN}

echo "Aggregation complete."
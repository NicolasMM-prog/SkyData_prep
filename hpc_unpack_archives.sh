#!/bin/bash

# ==============================================================================
# Slurm Submission Script for Unpacking TAR Archives in Parallel
# ==============================================================================
#
# This script unpacks all .tar files from a source directory into a destination
# directory. It uses a Slurm job array to process each archive in a separate,
# parallel job task.
#
# HOW TO USE:
# 1. Run the "CHECK" command below to see how many .tar files you have.
#    `ls -1 /scratch/376/vsc37618/input_archives/*.tar | wc -l`
#
# 2. Edit the --array line below. If the command in step 1 returned "25",
#    you would set --array=0-24.
#
# 3. Submit the script to the queue:
#    `sbatch unpack_archives.sh`
#
# ==============================================================================

# --- Slurm Resource Allocation ---

#SBATCH --job-name=unpack_tarballs
#SBATCH --output=slurm_logs/unpack_%A_%a.out  # Unique log for each file
#SBATCH --error=slurm_logs/unpack_%A_%a.err   # Unique error log for each file

# This is an I/O-heavy job, not CPU-heavy. A standard partition is fine.
# We request minimal resources for each unpacking task.
#SBATCH --partition=batch
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1  # Unpacking is single-threaded
#SBATCH --mem=4G             # 4GB of memory should be plenty
#SBATCH --time=00:30:00      # 30 minutes per archive (adjust if your files are huge)

# !!! CRITICAL !!!
# Set the array range here. It should be from 0 to (NUMBER_OF_FILES - 1).
# Example: For 25 files, use --array=0-24
#SBATCH --array=0-209  # <-- EDIT THIS LINE

# ==============================================================================
# --- Configuration ---
# ==============================================================================
# Define the source and destination directories.
# Using readonly makes them constants to prevent accidental changes.

readonly SOURCE_DIR="/lustre1/scratch/376/vsc37618/input_archives"
readonly DEST_DIR="/lustre1/scratch/376/vsc37618/input_videos"


# ==============================================================================
# --- Script Execution ---
# ==============================================================================

echo "--- Starting Unpack Job ---"
echo "  Job Array ID: $SLURM_ARRAY_JOB_ID"
echo "  Task ID: $SLURM_ARRAY_TASK_ID"
echo "  Source Directory: $SOURCE_DIR"
echo "  Destination Directory: $DEST_DIR"
echo "---------------------------"

# --- Safety Checks ---

# Ensure the log directory exists
mkdir -p slurm_logs

# Ensure the destination directory exists, create it if not
mkdir -p "$DEST_DIR"

# Get all .tar files into a Bash array. The parentheses are what create the array.
# Quoting protects against filenames with spaces.
TAR_FILES=("$SOURCE_DIR"/*.tar)

# Check if the Task ID from Slurm is valid for our array of files
if [ -z "${TAR_FILES[$SLURM_ARRAY_TASK_ID]}" ] || [ ! -f "${TAR_FILES[$SLURM_ARRAY_TASK_ID]}" ]; then
    echo "Error: Task ID $SLURM_ARRAY_TASK_ID is out of bounds or file does not exist."
    echo "Total .tar files found: ${#TAR_FILES[@]}. Make sure your --array range is correct."
    exit 1
fi

# --- The Core Task ---

# Select the specific .tar file for this job task using the array index
FILE_TO_UNPACK="${TAR_FILES[$SLURM_ARRAY_TASK_ID]}"

echo "Task $SLURM_ARRAY_TASK_ID is unpacking: $(basename "$FILE_TO_UNPACK")"

# Use the 'tar' command to unpack the archive.
# -x : eXtract
# -f : specifies the File to use
# -C : Change directory to the destination *before* unpacking. This is CRITICAL.
#      It ensures the contents are placed inside DEST_DIR.
tar -xf "$FILE_TO_UNPACK" -C "$DEST_DIR"

# Check the exit code of the tar command to see if it was successful
if [ $? -eq 0 ]; then
    echo "Successfully unpacked $(basename "$FILE_TO_UNPACK")"
else
    echo "Error: Failed to unpack $(basename "$FILE_TO_UNPACK")"
    exit 1
fi

echo "--- Unpack Job Task $SLURM_ARRAY_TASK_ID Finished ---"
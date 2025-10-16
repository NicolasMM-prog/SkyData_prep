#!/bin/bash

#=======================================================
# Slurm Script to Verify Pipeline Completeness
#=======================================================
#
# This script runs the `verify_pipeline_completeness.py` auditor.
# It should be run only AFTER the main frame extraction job array and
# the `aggregate_results.sh` script have both finished successfully.
#
#=======================================================

#SBATCH --clusters=wice
#SBATCH --job-name=verify_completeness
#SBATCH --partition=batch      # A small job, any partition is fine
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1      # A single-threaded task
#SBATCH --mem=8G               # 8GB is very safe for reading the lists into memory
#SBATCH --time=00:15:00      # 15 minutes should be more than enough
#SBATCH --account=lp_electa_ds_energy

# --- Define log file paths ---
# It's good practice to create the log directories beforehand
# mkdir -p /lustre1/scratch/376/vsc37618/slurm_logs/pipeline_check/

#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/pipeline_check/verify_completeness_%A.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/pipeline_check/verify_completeness_%A.err


# --- Environment Setup ---
echo "========================================================================"
echo "--- Setting up Environment for Verification Script ---"
echo "========================================================================"

module purge
module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0


# Activate the same virtual environment used by your other scripts
source /lustre1/scratch/376/vsc37618/venv_batch_sapphirerapids/bin/activate

echo "Environment ready."


# --- Script Execution ---
echo "========================================================================"
echo "--- Running Pipeline Sanity Check ---"
echo "========================================================================"

# Define the location of your scripts
readonly SCRIPT_DIR="/lustre1/scratch/376/vsc37618/src/"
readonly PYTHON_SCRIPT="verify_pipeline_completeness.py"

# Change to the script directory to ensure any relative paths are handled correctly
cd "$SCRIPT_DIR"

# Run the Python auditor script
python "$PYTHON_SCRIPT"

# Check the exit code of the Python script for good measure
if [ $? -eq 0 ]; then
    echo "Verification script completed successfully."
else
    echo "Warning: Verification script exited with a non-zero status."
fi

echo "========================================================================"
echo "--- Verification Job Finished ---"
echo "========================================================================"
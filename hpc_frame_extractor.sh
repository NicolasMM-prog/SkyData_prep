#!/bin/bash 

# ==============================================================================
# Slurm Submission Script for HPC Video Processing with Local Staging
# ==============================================================================
# This script is designed to be run in two phases:
# 1. A single job to generate the master list of videos.
# 2. A large job array to process all videos in parallel, one chunk per job task.
# ==============================================================================

# ------------------------------------------------------------------------------
# --- Slurm Resource Allocation ---
# ------------------------------------------------------------------------------

#========================================================================
# Slurm Job Submission Script 
# ========================================================================
#
# --job-name: The name of your job, as it will appear in the queue.
#
# --output/--error: Where to save the standard output and error of this script.
# %A is the Job Array ID (the master job number).
# %a is the Task ID for each specific chunk (e.g., 0, 1, 2...).
# This creates a unique log file for each chunk, which is essential for debugging.
#
# --partition: The partition (queue) to submit the job to.
# 'batch_icelake' is a good choice for this CPU-intensive task.
#
# --nodes: We want each task to run on its own, single node.
#
# --ntasks-per-node: We are running one main script per node. The script
# itself will handle parallelism internally using multiprocessing.
#
# --cpus-per-task: This is CRITICAL. Your Python script uses all available
# cores. We must request all cores on the node for our single task.
# IceLake nodes have 72 cores (2 CPUs * 36 cores/CPU).
#
# --mem: Request memory. A value of '0' tells Slurm to allocate all
# available memory on the node to this job, which is good practice when
# you have reserved all the CPUs.
#
# --time: The maximum wall-clock time for each task. If a task runs longer,
# it will be killed. Format: HH:MM:SS. Adjust this based on your estimates.
#
# --array: This defines the job array. It will create tasks with IDs from
# 0 to 39 (a total of 40 tasks). This number MUST match the --total-chunks
# argument you pass to your Python script.


#SBATCH --clusters=wice
#SBATCH --job-name=frame_extractor
#SBATCH --partition=batch_sapphirerapids
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=48
#SBATCH --mem=200G
#SBATCH --time=00:30:00
#SBATCH --account=intro_vsc37618
#SBATCH --array=0-2

#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/frame_extractor/output/frame_extractor%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/frame_extractor/error/frame_extractor%A_%a.err


# Array should be as long as TOTAL_CHUNKS,
# because each worker gets a unique chunk of videos to process.
# ==============================================================================
# --- Job Environment Setup ---
# ==============================================================================

module purge

module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

echo "Python module loaded" 

source /lustre1/scratch/376/vsc37618/venv_sapphirerapids/bin/activate
echo "Virtual environment activated."

readonly SCRIPT_DIR="/lustre1/scratch/376/vsc37618/src/"
readonly PYTHON_SCRIPT="hpc_frame_extractor.py"
readonly TOTAL_CHUNKS=15 # SHOULD MATCH ARRAY SIZE
readonly TESTING_LIMIT=3000 # Limit for testing purposes, adjust as needed

# ==============================================================================
# --- Script Execution ---
# ==============================================================================

echo "========================================================================="
echo "--- Slurm Job Details ---"
echo "  Job ID: $SLURM_JOB_ID"
echo "  Job Array ID: $SLURM_ARRAY_JOB_ID"
echo "  Task ID (Chunk ID): $SLURM_ARRAY_TASK_ID"
echo "  Running on node: $(hostname)"
echo "  Number of CPU cores allocated: $SLURM_CPUS_PER_TASK"
echo "========================================================================="

cd "$SCRIPT_DIR"

# Execute the Python script.

python "$PYTHON_SCRIPT" \
    --chunk-id="$SLURM_ARRAY_TASK_ID" \
    --total-chunks="$TOTAL_CHUNKS" \
    --limit="$TESTING_LIMIT"
echo "========================================================================="
echo "--- Job Task $SLURM_ARRAY_TASK_ID Finished ---"
echo "========================================================================="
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
#
# This section tells Slurm how to run our job. We request resources for each
# individual task in our job array.
# ------------------------------------------------------------------------------

# --job-name: The name of your job, as it will appear in the queue.
#SBATCH --job-name=video-processing

# --output/--error: Where to save the standard output and error of this script.
# %A is the Job Array ID (the master job number).
# %a is the Task ID for each specific chunk (e.g., 0, 1, 2...).
# This creates a unique log file for each chunk, which is essential for debugging.
#SBATCH --output=slurm_logs/video_processing_%A_%a.out
#SBATCH --error=slurm_logs/video_processing_%A_%a.err

# --partition: The partition (queue) to submit the job to.
# 'batch_icelake' is a good choice for this CPU-intensive task.
#SBATCH --partition=batch_icelake

# --nodes: We want each task to run on its own, single node.
#SBATCH --nodes=1

# --ntasks-per-node: We are running one main script per node. The script
# itself will handle parallelism internally using multiprocessing.
#SBATCH --ntasks-per-node=1

# --cpus-per-task: This is CRITICAL. Your Python script uses all available
# cores. We must request all cores on the node for our single task.
# IceLake nodes have 72 cores (2 CPUs * 36 cores/CPU).
#SBATCH --cpus-per-task=72

# --mem: Request memory. A value of '0' tells Slurm to allocate all
# available memory on the node to this job, which is good practice when
# you have reserved all the CPUs.
#SBATCH --mem=0

# --time: The maximum wall-clock time for each task. If a task runs longer,
# it will be killed. Format: HH:MM:SS. Adjust this based on your estimates.
#SBATCH --time=04:00:00

# --array: This defines the job array. It will create tasks with IDs from
# 0 to 39 (a total of 40 tasks). This number MUST match the --total-chunks
# argument you pass to your Python script.
#SBATCH --array=0-39

# ==============================================================================
# --- Job Environment Setup ---
#
# This section prepares the environment for our Python script.
# ==============================================================================

# --- IMPORTANT: Configure these variables ---

# Set the path to the directory containing your Python script.
# The '$HOME' variable usually points to your home directory.
readonly SCRIPT_DIR="$HOME/path/to/your/code"

# Set the name of your Python script.
readonly PYTHON_SCRIPT="process_videos_hpc.py"

# Set the total number of chunks. This MUST match the --array value above.
readonly TOTAL_CHUNKS=40

# --- End of Configuration ---

# Load any necessary modules (e.g., a specific version of Python, CUDA, etc.)
# This part is specific to your HPC cluster's setup. It might be empty if
# you use a Conda environment.
# Example:
# module load Python/3.10.8

# Activate your Python virtual environment (e.g., Conda or venv)
# This ensures that your script uses the correct Python interpreter and libraries.
# source /path/to/your/conda/envs/my_video_env/bin/activate

# ==============================================================================
# --- Script Execution ---
#
# This is where the work happens. Slurm runs this section for each task in the
# job array.
# ==============================================================================

echo "========================================================================="
echo "--- Slurm Job Details ---"
echo "  Job ID: $SLURM_JOB_ID"
echo "  Job Array ID: $SLURM_ARRAY_JOB_ID"
echo "  Task ID (Chunk ID): $SLURM_ARRAY_TASK_ID"
echo "  Running on node: $(hostname)"
echo "  Number of CPU cores allocated: $SLURM_CPUS_PER_TASK"
echo "========================================================================="

# Change to the directory where your script is located.
cd "$SCRIPT_DIR"

# Execute the Python script.
# Slurm automatically sets the $SLURM_ARRAY_TASK_ID environment variable for each task.
# We pass this task ID to our script's --chunk-id argument.
# This is how each task knows which part of the data it needs to process.
python "$PYTHON_SCRIPT" \
    --chunk-id="$SLURM_ARRAY_TASK_ID" \
    --total-chunks="$TOTAL_CHUNKS"

echo "========================================================================="
echo "--- Job Task $SLURM_ARRAY_TASK_ID Finished ---"
echo "========================================================================="
#!/bin/bash

# ==============================================================================
# Slurm Submission Script for vLLM Server on HPC
# ==============================================================================


#SBATCH --clusters=wice
#SBATCH --job-name=vllm-server
#SBATCH --partition=interactive         # Request a node from the A100 partition
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --gpus-per-node=1            # Request one A100 GPU
#SBATCH --cpus-per-task=32           # Request a good number of CPU cores for the server
#SBATCH --mem=256G                   # Request a generous amount of memory
#SBATCH --time=01:00:00              # Set a time limit (e.g., 1 hour for testing)
#SBATCH --array=0-0                # Single job, no array needed
#SBATCH --account=intro_vsc37618

#SBATCH --output=slurm_vllm_server_%j.out
#SBATCH --error=slurm_vllm_server_%j.err



# The vLLM server needs to listen on all network interfaces (0.0.0.0)

# =======================================================================
# --- Environment Setup ---
# ========================================================================

module purge 
module load cluster/wice/interactive
module load Python/3.11.5-GCCcore-13.2.0
module load CUDA/12.4.0

echo "Python and CUDA module loaded"


readonly SCRIPT_DIR="/lustre1/scratch/376/vsc37618/"
readonly PYTHON_SCRIPT="hpc_run_inference_client.py"



source "${SCRIPT_DIR}/venv_interactive/bin/activate"
echo "Virtual environment activated."


# =======================================================================
# --- Slurm Job Details ---
# ========================================================================

echo "--- VLLM Self-Contained Worker ---"
echo "Master Job ID: $SLURM_ARRAY_JOB_ID"
echo "My Task ID: $SLURM_ARRAY_TASK_ID"
echo "Running on node: $(hostname)"
echo "--------------------------------"

# =======================================================================
# --- Start the vLLM Server ---
# ========================================================================


# 1. Start the vLLM server in the BACKGROUND
#    It listens on localhost, as the client is on the same node.
echo "Starting vLLM server in the background..."
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-VL-7B-Instruct \
    --host "localhost" \
    --port 8000 \
    --tensor-parallel-size 1 &

# Capture the Process ID (PID) of the server so we can stop it later
SERVER_PID=$!
echo "Server started with PID: $SERVER_PID"

# IMPORTANT: Wait for the server to fully initialize and load the model.
# A large model can take 30-60 seconds. If the client starts too early,
# it will fail to connect. Adjust this time if needed.
echo "Waiting 45 seconds for server to load model..."
sleep 45


# 2. Start the Python client script in the FOREGROUND
#    The script will run until it finishes processing its batch of images.
#    - We tell it to connect to localhost.
#    - We pass it its unique Task ID and the total number of tasks.
echo "Starting inference client..."
python hpc_run_inference_client.py \
    --vllm_host "localhost" \
    --vllm_port 8000 \
    --task_id $SLURM_ARRAY_TASK_ID \
    --total_tasks $SLURM_ARRAY_TASK_COUNT

    # The script will pause here until the python client finishes its work.
echo "Client has finished."

# 3. Clean up and stop the background server process
echo "Shutting down vLLM server (PID: $SERVER_PID)..."
kill $SERVER_PID

# Wait for the server process to terminate completely
wait $SERVER_PID
echo "Server has been shut down."

echo "Worker task $SLURM_ARRAY_TASK_ID is complete."
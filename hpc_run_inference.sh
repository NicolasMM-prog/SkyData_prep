#!/bin/bash

# ==============================================================================
# Slurm Submission Script for vLLM Server on HPC
# ==============================================================================


#SBATCH --clusters=wice
#SBATCH --job-name=vllm_server_inference
#SBATCH --partition=gpu_a100         # Request a node from the V100 partition
#SBATCH --account=intro_vsc37618           # Your VSC account

# --- Primary Scaling Parameter: Number of Workers ---
#SBATCH --array=0-0

# --- Per-Worker Resource Configuration ---
#SBATCH --nodes=1
#SBATCH --ntasks=1 # this is the amount of times the slurm script is run, not the number of workers
#SBATCH --gpus-per-node=1

## --- Tunable Per-Worker Parameters ---
#SBATCH --cpus-per-task=8
#SBATCH --mem=100G
#SBATCH --time=01:00:00


#SBATCH --output=slurm_vllm_server_%j.out
#SBATCH --error=slurm_vllm_server_%j.err



# The vLLM server needs to listen on all network interfaces (0.0.0.0)

# =======================================================================
# --- Environment Setup ---
# ========================================================================

module purge 
module load cluster/wice/gpu_a100
module load GCCcore/13.3.0

module load Python/3.12.3-GCCcore-13.3.0
module load CUDA/12.4.0
echo "Python and CUDA module loaded"



readonly MODEL_API_NAME="Qwen/Qwen2-VL-72B-Instruct"
readonly TENSOR_PARALLEL_SIZE=1
readonly NUM_IMAGES=628 # Number of images to process per worker - for TESTING 

readonly PROJECT_DIR="/lustre1/scratch/376/vsc37618"
readonly VENV_NAME="venv_gpu_a100"
readonly PYTHON_SCRIPT="hpc_run_inference_client.py"
readonly DB_ROOT_PATH="/lustre1/scratch/376/vsc37618/output_frames/tmp_chunk000/images"
readonly VLLM_HOST="localhost"  # For the co-located model, this is always localhost
readonly VLLM_PORT=8000
readonly MY_CACHE_DIR="/lustre1/scratch/376/vsc37618/triton_cache"


source "${PROJECT_DIR}/${VENV_NAME}/bin/activate"
echo "Virtual environment activated."

mkdir -p "${MY_CACHE_DIR}"
export TRITON_CACHE_DIR="${MY_CACHE_DIR}"

echo "Triton cache directory set to: ${TRITON_CACHE_DIR}"
    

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


# --- Step 2: Start vLLM Server as a Background Process ---
echo "INFO: Starting vLLM server for model [${MODEL_NAME}]..."
vllm serve  "${MODEL_API_NAME}" \
    --host "${VLLM_HOST}" \
    --max-model-len 8192 \
    --port ${VLLM_PORT} \
    --tensor-parallel-size ${TENSOR_PARALLEL_SIZE} &

# Capture the Process ID (PID) of the server so we can stop it later
SERVER_PID=$!
echo "Server started with PID: $SERVER_PID"

echo "Waiting 45 seconds for server to load model..." 
sleep 45


# --- Step 3: Run the Python Client in the Foreground ---
echo "INFO: Starting Python inference client..."
python "${PROJECT_DIR}/"${src}"/${PYTHON_SCRIPT}" \
    --vllm_host "${VLLM_HOST}" \
    --vllm_port ${VLLM_PORT} \
    --llm_model "${MODEL_API_NAME}" \
    --db_root "${DB_ROOT_PATH}" \
    --worker_id 1 \                             # THIS SHOULD BE SET TO THE SLURM ARRAY TASK ID !!!!! 
    --total_workers 1  \
    --num_images ${NUM_IMAGES}                         # THIS SHOULD BE SET TO THE TOTAL NUMBER OF WORKERS IN THE SLURM ARRAY !!!!!
echo "INFO: Python client has finished its work."



# --- Step 4: Cleanup ---
echo "INFO: Shutting down vLLM server (PID: ${SERVER_PID})..."
kill ${SERVER_PID}
wait ${SERVER_PID} # Wait for the server process to terminate
echo "INFO: Server has been shut down." 
echo


echo "================================================="
echo "  WORKER TASK ${SLURM_ARRAY_TASK_ID} COMPLETE"
echo "================================================="
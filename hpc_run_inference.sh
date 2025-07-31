#!/bin/bash

# ==============================================================================
# Slurm Submission Script for vLLM Server on HPC
# ==============================================================================


#SBATCH --clusters=wice
#SBATCH --job-name=vllm_server_inference
#SBATCH --partition=gpu_h100         # Request a node from the V100 partition
#SBATCH --account=intro_vsc37618           # Your VSC account

# --- Primary Scaling Parameter: Number of Workers ---
#SBATCH --array=0-0

# --- Per-Worker Resource Configuration ---
#SBATCH --nodes=1
#SBATCH --ntasks=1 # this is the amount of times the slurm script is run, not the number of workers
#SBATCH --gpus-per-node=1

## --- Tunable Per-Worker Parameters ---
#SBATCH --cpus-per-task=16
#SBATCH --mem=100G
#SBATCH --time=01:00:00


#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/vllm_server_/vllm_server_%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/vllm_server_/vllm_server_%A_%a.err



# The vLLM server needs to listen on all network interfaces (0.0.0.0)

# =======================================================================
# --- Environment Setup ---
# ========================================================================

module purge 
module load cluster/wice/gpu_h100
module load GCCcore/13.3.0

module load Python/3.12.3-GCCcore-13.3.0
module load CUDA/12.4.0
echo "Python and CUDA module loaded"

export multiprocessing_start_method=forkserver

readonly MODEL_API_NAME="Benasd/Qwen2.5-VL-72B-Instruct-AWQ"
readonly TENSOR_PARALLEL_SIZE=1
readonly NUM_IMAGES=628 # Number of images to process per worker - for TESTING 
readonly VENV_NAME="venv_gpu_h100"

readonly PROJECT_DIR="/lustre1/scratch/376/vsc37618"
readonly SRC_DIR="src"
readonly PYTHON_SCRIPT="hpc_run_inference.py"
readonly DB_ROOT_PATH="/lustre1/scratch/376/vsc37618/output_frames/tmp_chunk_000/images"
readonly VLLM_HOST="localhost"  # For the co-located model, this is always localhost
readonly MODEL_NAME=$(echo "${MODEL_API_NAME}" | sed 's/\//-/g')
readonly VLLM_PORT=8000
readonly SERVER_STARTUP_TIME=1800

readonly RUN_ID=$(date +%Y%m%d_%H%M)
readonly RESULTS_DIR="${PROJECT_DIR}/results/${MODEL_NAME}/${RUN_ID}"

mkdir -p "${RESULTS_DIR}"
echo "Results for this run will be saved in: ${RESULTS_DIR}"

# --- REDIRECT ALL MAJOR CACHES TO SCRATCH ---

readonly CACHE_PARENT_DIR="${PROJECT_DIR}/.cache"
mkdir -p "${CACHE_PARENT_DIR}"

# 1. Hugging Face Cache (models, datasets)
export HF_HOME="${CACHE_PARENT_DIR}/huggingface"
mkdir -p "${HF_HOME}"

# 2. Triton Cache (compiled GPU kernels)
export TRITON_CACHE_DIR="${CACHE_PARENT_DIR}/triton"
mkdir -p "${TRITON_CACHE_DIR}"

# 3. Pip Cache (downloaded package files)
export PIP_CACHE_DIR="${CACHE_PARENT_DIR}/pip"
mkdir -p "${PIP_CACHE_DIR}"

# 4. PyTorch / vLLM Compilation Cache (TorchDynamo)
export VLLM_CACHE_DIR="${CACHE_PARENT_DIR}/vllm"
mkdir -p "${VLLM_CACHE_DIR}"

# 5. General Pytorch Hub Cache
export TORCH_HOME="${CACHE_PARENT_DIR}/torch"
mkdir -p "${TORCH_HOME}"

# 6. Microsoft Playwright Cache
export PLAYWRIGHT_BROWSERS_PATH="${CACHE_PARENT_DIR}/playwright"
mkdir -p "${PLAYWRIGHT_BROWSERS_PATH}"

echo "All caches have been successfully redirected to: ${CACHE_PARENT_DIR}"
echo "----------------------------------------------------"

# --- Log files directory --- 
    
readonly LOG_DIR="${PROJECT_DIR}/slurm_logs"
mkdir -p "${LOG_DIR}"

# -- Activate Virtual Environment --- 

source "${PROJECT_DIR}/${VENV_NAME}/bin/activate"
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

echo "INFO: Starting vLLM server for model [${MODEL_API_NAME}]..."
vllm serve "${MODEL_API_NAME}" \
    --host "${VLLM_HOST}" \
    --max-model-len 4096 \
    --port ${VLLM_PORT} \
    --tensor-parallel-size ${TENSOR_PARALLEL_SIZE} \
    --gpu-memory-utilization 0.85 \
    --disable-custom-all-reduce &

# Capture the Process ID (PID) of the server so we can stop it later
SERVER_PID=$!
echo "Server started with PID: $SERVER_PID"

echo "Waiting for vLLM server to become ready..."
start_time=$(date +%s)
while ! curl -s http://${VLLM_HOST}:${VLLM_PORT}/health > /dev/null; do
    now=$(date +%s)
    if (( now - start_time > SERVER_STARTUP_TIME )); then
        echo "Server did not start within 5 minutes. Aborting."
        kill ${SERVER_PID}
        exit 1
    fi
    echo "Server not ready yet. Waiting 5 seconds..."
    sleep 5
done
echo "Server is ready!"

# ==============================================================================
#                       --- BACKGROUND MONITORING ---
# ==============================================================================
readonly MONITOR_LOG="${LOG_DIR}/monitoring_job_${SLURM_JOB_ID}.log"

echo "--- STARTING BACKGROUND MONITORING ---"
echo "Monitoring output will be written to ${MONITOR_LOG}"

# This loop will run in the background. It will run 'nvidia-smi' and 'top'
# every 10 seconds and append the output to our log file.
while true; do
    echo "--- TIMESTAMP: $(date) ---" >> "${MONITOR_LOG}"
    nvidia-smi >> "${MONITOR_LOG}" # Report on GPU usage
    echo >> "${MONITOR_LOG}" 
    top -b -n 1 | head -n 20 >> "${MONITOR_LOG}" # Report on top CPU/Memory processes (b=batch mode, n=1 iteration)
    echo "---------------------------------" >> "${MONITOR_LOG}"
    sleep 10
done &


# Capture the Process ID (PID) of our monitoring loop so we can stop it later
MONITOR_PID=$!
echo "Monitoring started with PID: ${MONITOR_PID}"

# =======================================================================
# --- Run the Python Client (The Main Workload) ---
# ========================================================================

# IMPORTANT TO CHANGE WORKER_ID AND TOTAL_WORKERS EQUAL TO NUMBER OF CHUNKS 

echo "INFO: Starting Python inference client..."
python "${PROJECT_DIR}/${SRC_DIR}/${PYTHON_SCRIPT}" --vllm_host "${VLLM_HOST}" --llm_model "${MODEL_API_NAME}" --image_dir "${DB_ROOT_PATH}" --output_dir "${RESULTS_DIR}" --worker_id 1 --total_workers 1 --num_images ${NUM_IMAGES}
echo "INFO: Python client has finished its work."

# ==============================================================================
#                           --- CLEANUP ---
# ==============================================================================

echo "--- CLEANING UP PROCESSES ---"

# --- Step 1: Stop the background monitoring ---
echo "Stopping monitoring process (PID: ${MONITOR_PID})..."
kill ${MONITOR_PID}


# --- Step 2: Stop the vLLM server ---
echo "Stopping vLLM server (PID: ${SERVER_PID})..."
kill ${SERVER_PID}
wait ${SERVER_PID}

echo "--- PROCESSES CLEANED UP ---"

# ==============================================================================
#                        --- FINAL REPORTING ---
# ==============================================================================

echo "========================================================================="
echo "               PERFORMANCE MONITORING REPORT"
echo "========================================================================="

cat "${MONITOR_LOG}"
echo "========================================================================="
echo "                END OF PERFORMANCE REPORT"
echo "========================================================================="

# Clean up the temporary monitoring log file
rm "${MONITOR_LOG}"

echo "Job complete."
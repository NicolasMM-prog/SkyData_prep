#!/bin/bash
#SBATCH --job-name=vllm-server
#SBATCH --partition=gpu_a100         # Request a node from the A100 partition
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --gpus-per-node=1            # Request one A100 GPU
#SBATCH --cpus-per-task=18           # Request a good number of CPU cores for the server
#SBATCH --mem=128G                   # Request a generous amount of memory
#SBATCH --time=01:00:00              # Set a time limit (e.g., 1 hour for testing)
#SBATCH --output=slurm_vllm_server_%j.out
#SBATCH --error=slurm_vllm_server_%j.err

# --- Environment Setup ---
# This part is specific to your HPC. You may need to load modules
# for Python, CUDA, etc. and activate your virtual environment.
# Example:
# module load Python/3.10.4
# module load CUDA/12.1
# source /path/to/your/venv/bin/activate

echo "--- VLLM Server Job ---"
echo "Job ID: $SLURM_JOB_ID"
echo "Running on node: $(hostname)"
echo "CUDA Devices: $CUDA_VISIBLE_DEVICES"
echo "-----------------------"

# The vLLM server needs to listen on all network interfaces (0.0.0.0)
# to be reachable from other nodes in the cluster.
python -m vllm.entrypoints.openai.api_server \
    --model Qwen/Qwen2.5-VL-7B-Instruct \
    --host 0.0.0.0 \
    --port 8000 \
    --tensor-parallel-size 1
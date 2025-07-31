#!/bin/bash

#=======================================================
# Slurm Script to Generate the Master Video List
#=======================================================
#SBATCH --clusters=wice
#SBATCH --job-name=generate_video_list
#SBATCH --output=slurm_logs/generate_list_%j.out
#SBATCH --error=slurm_logs/generate_list_%j.err
#SBATCH --partition=batch_sapphirerapids  # Or any suitable partition
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1                 # Only needs one core
#SBATCH --mem=4G                          # Doesn't need much memory
#SBATCH --time=00:20:00                   # 20 minutes should be plenty
#SBATCH --account=intro_vsc37618

#SBATCH --array=0-0                       # Single task for list generation
#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/video_list_%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/video_list_%A_%a.err

# --- Environment Setup ---
echo "Setting up environment for list generation..."

module purge
module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

source /lustre1/scratch/376/vsc37618/venv_sapphirerapids/bin/activate
echo "Environment ready."

# --- Script Execution ---
readonly SCRIPT_DIR="/lustre1/scratch/376/vsc37618/"
readonly PYTHON_SCRIPT="hpc_frame_extractor.py"

cd "$SCRIPT_DIR"

echo "Running Python script to generate the video list..."

# This is the key part: run the script with the --generate-list flag
python "$PYTHON_SCRIPT" --generate-list

echo "List generation script finished."
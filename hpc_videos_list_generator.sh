#!/bin/bash

#=======================================================
# Slurm Script to Generate the Master Video List
#=======================================================
#SBATCH --clusters=wice
#SBATCH --job-name=generate_video_list
#SBATCH --partition=batch_sapphirerapids  
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=1                
#SBATCH --mem=4G                          
#SBATCH --time=00:20:00                   
#SBATCH --account=<your_credit_account>   # set to your own VSC credit account

#SBATCH --array=0-0                       # Single task for list generation

# mkdir -p ${VSC_SCRATCH}/slurm_logs/videos_list_generator/

#SBATCH --output=slurm_logs/videos_list_generator/output/video_list_%A_%a.out
#SBATCH --error=slurm_logs/videos_list_generator/error/video_list_%A_%a.err

# --- Environment Setup ---
echo "Setting up environment for list generation..."

module purge
module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

source ${VSC_SCRATCH}/venv_batch_sapphirerapids/bin/activate
echo "Environment ready."

# --- Script Execution ---
readonly SCRIPT_DIR="${VSC_SCRATCH}/src/"
readonly PYTHON_SCRIPT="hpc_frame_extractor.py"

cd "$SCRIPT_DIR"

echo "Running Python script to generate the video list..."

#  --generate-list flag to run script in list generation mode
python "$PYTHON_SCRIPT" --generate-list

echo "List generation script finished."
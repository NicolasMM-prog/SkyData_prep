#!/bin/bash
#SBATCH --job-name=data_completeness_analysis
#SBATCH --partition=batch_icelake
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:15:00
#SBATCH --output=slurm_robust_analysis_%j.out
#SBATCH --error=slurm_robust_analysis_%j.err

# --- Environment Setup ---
module purge

module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

echo "Python module loaded" 

source /lustre1/scratch/376/vsc37618/venv_sapphirerapids/bin/activate
echo "Virtual environment activated."

# --- Configuration ---


INPUT_PATH="/lustre1/scratch/376/vsc37618/input_videos"
OUTPUT_PATH="/lustre1/scratch/376/vsc37618/input_videos"

readonly SCRIPT_DIR="/lustre1/scratch/376/vsc37618/src/"
readonly PYTHON_SCRIPT="hpc_data_completeness_analysis.py"

# --- Execution ---
echo "--- Robust Dataset Minute Analysis Job ---"
echo "Job ID: $SLURM_JOB_ID"
echo "Running on node: $(hostname)"
echo "Input Directory: $INPUT_PATH"
echo "Output Directory: $OUTPUT_PATH"
echo "------------------------------------------"

# Run the new, more robust Python script

cd "$SCRIPT_DIR"

python "$PYTHON_SCRIPT" \
    --input_dir "$INPUT_PATH" \
    --output_dir "$OUTPUT_PATH"

echo "Job finished."
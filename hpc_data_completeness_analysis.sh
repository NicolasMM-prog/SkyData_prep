#!/bin/bash
#SBATCH --clusters=wice
#SBATCH --job-name=data_completeness_analysis
#SBATCH --partition=batch_sapphirerapids
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:15:00
#SBATCH --account=<your_credit_account>   # set to your own VSC credit account
#SBATCH --array=0-0
#SBATCH --output=slurm_logs/data_completeness_analysis_/output/data_completeness_analysis_%A_%a.out
#SBATCH --error=slurm_logs/data_completeness_analysis_/error/data_completeness_analysis_%A_%a.err
# ==============================================================================

# --- Environment Setup ---
module purge

module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

echo "Python module loaded" 

source ${VSC_SCRATCH}/venv_batch_sapphirerapids/bin/activate
echo "Virtual environment activated."

# --- Configuration ---


INPUT_PATH="${VSC_SCRATCH}/input_videos"
OUTPUT_PATH="${VSC_SCRATCH}/input_videos"

readonly SCRIPT_DIR="${VSC_SCRATCH}/src/"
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
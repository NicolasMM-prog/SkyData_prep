#!/bin/bash
#SBATCH --clusters=wice
#SBATCH --job-name=data_completeness_analysis
#SBATCH --partition=batch_sapphirerapids
#SBATCH --nodes=1
#SBATCH --ntasks-per-node=1
#SBATCH --cpus-per-task=8
#SBATCH --mem=16G
#SBATCH --time=00:15:00
#SBATCH --account=lp_electa_ds_energy
#SBATCH --array=0-0
#SBATCH --output=/lustre1/scratch/376/vsc37618/slurm_logs/data_completeness_analysis_/output/data_completeness_analysis_%A_%a.out
#SBATCH --error=/lustre1/scratch/376/vsc37618/slurm_logs/data_completeness_analysis_/error/data_completeness_analysis_%A_%a.err
# ==============================================================================

# --- Environment Setup ---
module purge

module load cluster/wice/batch_sapphirerapids
module load Python/3.12.3-GCCcore-13.3.0

echo "Python module loaded" 

source /lustre1/scratch/376/vsc37618/venv_batch_sapphirerapids/bin/activate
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
#!/bin/bash
#SBATCH --job-name=robust-minute-check
#SBATCH --partition=batch_icelake
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=01:00:00
#SBATCH --output=slurm_robust_analysis_%j.out
#SBATCH --error=slurm_robust_analysis_%j.err

# --- Environment Setup ---
# module load Python/3.10
# source /path/to/your/venv/bin/activate

# --- Configuration ---
INPUT_PATH="/scratch/leuven/XXX/username/input_videos"
OUTPUT_PATH="/scratch/leuven/XXX/username/analysis_reports"

# --- Execution ---
echo "--- Robust Dataset Minute Analysis Job ---"
echo "Job ID: $SLURM_JOB_ID"
echo "Running on node: $(hostname)"
echo "Input Directory: $INPUT_PATH"
echo "Output Directory: $OUTPUT_PATH"
echo "------------------------------------------"

# Run the new, more robust Python script
python analyze_completeness_robust.py \
    --input_dir "$INPUT_PATH" \
    --output_dir "$OUTPUT_PATH"

echo "Job finished."
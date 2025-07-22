#!/bin/bash
#SBATCH --job-name=data_completeness_analysis
#SBATCH --partition=batch_icelake
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=4G
#SBATCH --time=01:00:00
#SBATCH --output=slurm_robust_analysis_%j.out
#SBATCH --error=slurm_robust_analysis_%j.err

# --- Environment Setup ---
module load Python/3.12.3-GCCcore-13.3.0

# --- Configuration ---
INPUT_PATH="/lustre1/scratch/leuven/376/vsc37618/input_videos"
OUTPUT_PATH="/lustre1/scratch/leuven/376/vsc37618/input_videos"

# --- Execution ---
echo "--- Robust Dataset Minute Analysis Job ---"
echo "Job ID: $SLURM_JOB_ID"
echo "Running on node: $(hostname)"
echo "Input Directory: $INPUT_PATH"
echo "Output Directory: $OUTPUT_PATH"
echo "------------------------------------------"

# Run the new, more robust Python script
python hpc_completeness_analysis.py \
    --input_dir "$INPUT_PATH" \
    --output_dir "$OUTPUT_PATH"

echo "Job finished."
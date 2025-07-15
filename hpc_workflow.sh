# Request an interactive session with 1 CPU core for 1 hour
srun --pty --cpus-per-task=1 --time=01:00:00 bash```
After a moment, your command prompt will change. **You are no longer on the login node.** You now have a live command-line interface on a powerful compute node. This is where you test your `main()` function.

**Step 3: Interacting with your `main()` function**

Now you can run the script just like you would on your laptop.

*   **First, run in "Setup Mode" to create the master list:**

    ```bash
    # Make sure you are in the directory with your python script
    # Load any necessary modules first (your HPC will have docs on this)
    module load python/3.9.6
    module load opencv/4.5.3

    # Run the script with the --generate-list flag
    python your_script_name.py --generate-list
    ```
    You will see the output "Generating master video list..." right there in your terminal. You can check that the `all_video_paths.txt` file was created correctly.

*   **Second, test "Processing Mode" on a single, tiny chunk:**
    This proves that the core logic works.

    ```bash
    # Run the script to process chunk 0 of a (fake) 1000 chunks
    # We use a large number for total_chunks to ensure chunk 0 is very small
    python your_script_name.py --chunk-id=0 --total-chunks=1000
    ```
    You will see all the `print()` statements from your script in real-time: "Copying videos...", "Processing...", etc. You can then check the output directory on `/scratch` to see if the `.jpg` files, the error logs, and the CSV files were created as expected.

Once you are confident everything works, you exit the interactive session by typing `exit`. You are now back on the login node.

---

### Phase 2: Batch Submission for the Full-Scale Job (The "Real" Work)

You don't want to sit in an interactive session for 10 hours. Now you will create a "work order" (a job script) and give it to the foreman (SLURM) to run automatically.

**Step 1: Create the Job Script**

On the login node, you create a new file named `submit_video_job.sh`. This file contains the instructions for the foreman.

```bash
#!/bin/bash

# --- SLURM Work Order ---

# Job name for identification
#SBATCH --job-name=video_extraction

# Where to save the output and error logs of the job itself (not your script's logs)
#SBATCH --output=video_job_output_%A_%a.txt
#SBATCH --error=video_job_error_%A_%a.txt

# Request resources for each worker
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=96  # Use a full Sapphire Rapids node
#SBATCH --time=04:00:00       # Set a time limit (e.g., 4 hours)

# This is the magic line that creates 40 parallel jobs (from 0 to 39)
#SBATCH --array=0-39

# --- Job Steps ---

echo "Starting job array task ${SLURM_ARRAY_TASK_ID} on $(hostname)"

# Load the same software modules you used interactively
module load python/3.9.6
module load opencv/4.5.3

# The 'main' function interaction happens here!
# Define the total number of chunks
TOTAL_CHUNKS=40

# Define the script to run
PYTHON_SCRIPT="your_script_name.py"

# IMPORTANT: Only have the very first job (ID 0) generate the master list
if [ ${SLURM_ARRAY_TASK_ID} -eq 0 ]; then
    echo "Task 0: Generating master video list..."
    python $PYTHON_SCRIPT --generate-list
fi

# A barrier to ensure task 0 finishes creating the list before others proceed
# A simple sleep is often enough, but more robust methods exist for complex workflows
sleep 60 

echo "Processing chunk ${SLURM_ARRAY_TASK_ID}"
# Each job runs in "Processing Mode" with its unique ID
python $PYTHON_SCRIPT --chunk-id=${SLURM_ARRAY_TASK_ID} --total-chunks=${TOTAL_CHUNKS}

echo "Job array task ${SLURM_ARRAY_TASK_ID} finished."
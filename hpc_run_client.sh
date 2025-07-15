#!/bin/bash
#SBATCH --job-name=vllm-client
#SBATCH --partition=batch_icelake   # Run on a standard CPU node
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4           # The client is not very CPU intensive
#SBATCH --mem=8G                    # 8GB memory should be sufficient
#SBATCH --time=00:30:00             # Time limit for the client job
#SBATCH --output=slurm_client_%j.out
#SBATCH --error=slurm_client_%j.err

# --- Environment Setup ---
# Activate the same Python environment as the server.
# Example:
# module load Python/3.10.4
# source /path/to/your/venv/bin/activate

# Check if the VLLM_HOSTNAME is set
if [ -z "$VLLM_HOSTNAME" ]; then
    echo "Error: VLLM_HOSTNAME environment variable is not set."
    echo "Usage: sbatch --export=ALL,VLLM_HOSTNAME=<server_node_name> run_client.slurm"
    exit 1
fi

echo "--- VLLM Client Job ---"
echo "Job ID: $SLURM_JOB_ID"
echo "Running on node: $(hostname)"
echo "Connecting to VLLM Server at: $VLLM_HOSTNAME:8000"
echo "---------------------"

# Run the modified Python client script
# Process 200 images for this test run.
python run_inference_client.py \
    --vllm_host "$VLLM_HOSTNAME" \
    --port 8000 \
    --num_images 200```

---

### 3. Step-by-Step Instructions

1.  **Save the Code**: Save the modified Python code as `run_inference_client.py` and the two submission scripts as `start_vllm_server.slurm` and `run_client.slurm`.

2.  **Launch the vLLM Server**: Submit the server script to the Slurm scheduler.
    ```sh
    sbatch start_vllm_server.slurm
    ```
    This will return a job ID. Let's say it's `12345`.

3.  **Find the Server's Hostname**: You need to know which node the server is running on. Check the output file of the server job once it starts running. The node name will be printed at the top.
    ```sh
    # Wait a minute for the job to start, then check the output
    cat slurm_vllm_server_12345.out
    ```
    You will see a line like: `Running on node: gpu-node-01`. The hostname is `gpu-node-01`.

4.  **Launch the Client**: Now submit the client job, passing the server's hostname as an environment variable.
    ```sh
    # Replace 'gpu-node-01' with the actual hostname from the previous step
    sbatch --export=ALL,VLLM_HOSTNAME=gpu-node-01 run_client.slurm
    ```

5.  **Monitor and Check Results**: You can monitor the progress of your client job by checking its output file (`slurm_client_JOB_ID.out`). Once it's finished, the results will be in your DuckDB file (`/scratch/leuven/376/Qwen2.5-VL-7B-Instruct_cloudiness_results.duckdb`), and any errors will be logged in the corresponding `.log` file.

This minimal setup proves that the core components can communicate and work on the HPC infrastructure. From here, you can analyze the performance and begin scaling up by launching multiple server and client jobs.
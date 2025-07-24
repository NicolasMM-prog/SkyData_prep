"""
Cloudiness Index Inference Pipeline

This script processes fisheye sky images using a local vLLM server to extract
cloudiness indices (0–100) and stores the results in a DuckDB database.

- Connects to a running vLLM server specified by command-line arguments.
- Loads unprocessed .jpg images from DB_ROOT
- Sends images + prompt to vLLM via async HTTP (aiohttp)
- Extracts numeric response and logs any errors
- Stores results (image_id, cloudiness_index, path) in DuckDB
- Uses asyncio + semaphore to limit MAX_CONCURRENT_REQUESTS

Make sure vLLM server is running and model is loaded.
"""

import asyncio
import aiohttp
import base64
import random
import duckdb
import re
import time 
import argparse
import os

from tqdm.asyncio import tqdm
from pathlib import Path
from functools import partial


# --- Configuration --- 



MAX_CONCURRENT_REQUESTS = 16 # number of simultaneous requests to the vLLM server
RETRY_ATTEMPTS = 3


# --- Paths ---

VSC_SCRATCH_PATH_STR = os.environ.get('VSC_SCRATCH', './scratch')
VSC_SCRATCH_PATH = Path(VSC_SCRATCH_PATH_STR)

DB_ROOT = VSC_SCRATCH_PATH / "output_frames"

# vLLM API URL and Error Lock

ERROR_LOG_LOCK = asyncio.Lock()


# --- Utility Functions --- 

async def log_error(error_log_path: Path, message: str):
    """
    Log an error message to a centralized log file.
    """
    async with ERROR_LOG_LOCK:
        with error_log_path.open("a") as log_file:
            log_file.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n\n")


def get_all_image_paths(db_root: Path) -> list[Path]: # Improvement? Extracting only images from the DB that are valid - cross checking missing_and_erroneous_data file #


    """
    Recursively collect all .jpg image paths from the database

    """
    print(f"Searching for images in {db_root}...")
    paths = list(db_root.rglob("*.jpg"))
    print(f"Found {len(paths)} images in {db_root}")
    return paths

def image_to_base64(error_log_path: Path, image_path: Path) -> str:
    """
    Convert an image file to a base64 encoded string.
    """
    try:
        with image_path.open("rb") as image_file:
            return base64.b64encode(image_file.read()).decode('utf-8')
    except Exception as e:
        asyncio.run(log_error(error_log_path, f"Failed to read image {image_path}: {e}"))
        return ""
    
def extract_cloudiness_index(answer: str | None, image_path: Path) -> float | None:
    """
    Extract a number between 0 and 100 from the answer text.
    Returns None if no valid number is found.
    """

    if not answer: 
        return None
    if "N/A" in answer:
        return None 
    
    match = re.search(r'\b(\d{1,2}|100)(?:\.\d+)?\b', answer)
    if match:
        try:
            return float(match.group(1))
        except (ValueError, IndexError):
            return None
    return None



# ------------------------------------
#  vLLM and Database Logic
# ------------------------------------

async def process_image_vllm(session: aiohttp.ClientSession, 
                             image_path: Path,
                             vllm_api_url: str, 
                             db_path: Path,
                             error_log_path: Path,
                             model_name_for_api: str) -> None:
    """
    Async worker function that sends a single image to the vLLM server and writes the result to duckDB.
    """


    try:
        base64_image = image_to_base64(error_log_path,image_path)
    except Exception as e:
        await log_error(error_log_path, f"Failed to read or encode image {image_path.name} | Error: {e}")
        return 
    
    prompt = f"""
        You are a weather analysis expert specializing in judging the cloudiness of the sky based on fisheye sky camera footage. 
        Your task is to determine the cloudiness index (a whole number between 0 and 100) for each image. 

        Cloudiness scale reference:
        - 0-20: Clear sky, minimal clouds
        - 21-40: Partly cloudy
        - 41-60: Mostly cloudy  
        - 61-80: Overcast with breaks
        - 81-100: Complete overcast

        Note: Focus on the overall sky coverage visible in the fisheye view, accounting for the circular distortion where the horizon appears at the edges.
        Ignore bright areas caused by direct sunlight or lens flare when assessing cloud coverage. Focus only on actual cloud formations in the sky.

        The images are JPG files taken with a fisheye lens pointing upwards. 
        The filename format is: YYYYMMDD_HH_MM.jpg, where:
        - YYYYMMDD is the date (e.g., 20190122 for January 22, 2019).
        - HH_MM is the time in 24-hour format (e.g., 08_04 for 8:04 AM).

        Your response format must be:
        "FILENAME_OF_PICTURE": CLOUDINESS_INDEX

        For example:
        20190122_08_04: 65

        Important:
        - If you are unsure about the cloudiness index, respond with: "FILENAME_OF_PICTURE": "N/A"
        - Do not add any extra text or explanation.

        Now, analyze the image with the filename {image_path.name} and respond strictly in the format specified.
    """

    json_payload = {
        "model": model_name_for_api, # Must match the model loaded by the server
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                    }
                ]
            }
        ],
        "max_tokens": 25,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False}
    }

    answer_content = None 

    # --- Retry logic for network errors and API issues ---

    for attempt in range(RETRY_ATTEMPTS):
        try:
            # Call the LLM with the image
            async with session.post(vllm_api_url, json = json_payload) as response:
                if response.status == 200:
                    data = await response.json()
                    answer_content = data['choices'][0]['message']['content']
                    break
                else:
                    await log_error(error_log_path, f"API Error for {image_path}: Status {response.status}, Body {await response.text()}")
                
        except aiohttp.ClientError as e:
            await log_error(error_log_path, f"Network error for {image_path}: {e}")

        if attempt < RETRY_ATTEMPTS - 1:
            await asyncio.sleep(2 ** attempt)        


    # --- Process and write to DB ---

    cloudiness_index = extract_cloudiness_index(answer_content, image_path)
    if cloudiness_index is None:
        await log_error(error_log_path, f"Failed to extract cloudiness index from LLM answer for {image_path.name}. Answer was: {answer_content}")


    # Connect to the DuckDB database and write the result

    try:
        with duckdb.connect(database = str(db_path), read_only=False) as conn:
            unique_id = image_path.stem
            conn.execute("""
                INSERT INTO cloudiness_results (unique_id, cloudiness_index, image_path)
                VALUES (?, ?, ?)
                ON CONFLICT(unique_id) DO UPDATE SET
                    cloudiness_index = excluded.cloudiness_index,
                    image_path = excluded.image_path;
            """, (unique_id, cloudiness_index, str(image_path)))

    except Exception as e:
        await log_error(error_log_path, f"Database write failed for {image_path.name}: {e}")
        return




# ------------------------------------
#  vLLM Client Processing Function
# ------------------------------------
    
async def main(): 

    """
        Main async function to process images using a vLLM server.
        It initializes the vLLM server connection, gathers image paths, and processes them concurrently.
        
    """

    parser = argparse.ArgumentParser(description="vLLM Inference Client for Cloudiness Index")
    parser.add_argument("--vllm_host", type=str, required=True, help="Hostname or IP address of the vLLM server.")
    parser.add_argument("--llm_model", type=str, required=True, help="LLM model name (e.g. Qwen/Qwen2-VL-7B-Instruct) to use for inference.")
    parser.add_argument("--vllm_port", type=int, default=8000, help="Port of the vLLM server.")
    parser.add_argument("--num_images", type=int, default=None, help="Optional: Number of images to process from the chunk for this run.")
    parser.add_argument("--image_dir", type=str, required=True, help="Root directory where images are located.")
    parser.add_argument("--output_dir", type=str, required=True, help="Directory where results (database, logs) will be saved.") 
    parser.add_argument("--worker_id", type=int, required=True, help="The Slurm array task ID for this worker.")
    parser.add_argument("--total_workers", type=int, required=True, help="The total number of workers in the Slurm array.")

    # Arguments for Slurm job array processing 

    args = parser.parse_args()

    image_dir_path = Path(args.image_dir)
    output_dir_path = Path(args.output_dir)

    output_dir_path.mkdir(exist_ok=True)

    model_name_for_api = args.llm_model
    model_name = model_name_for_api.replace("/", "-")  # Replace slashes for file naming
    vllm_api_url = f"http://{args.vllm_host}:{args.vllm_port}/v1/chat/completions"
    
    
    db_path = output_dir_path / f"{model_name}_cloudiness_results.duckdb"
    error_log_path = output_dir_path / f"{model_name}_vLLM_inference_pipeline_errors.log"

    print(f"--- Configuration ---")
    print(f"LLM Model: {model_name_for_api}")
    print(f"VLLM Server URL: {vllm_api_url}")
    print(f"Image Database Root: {image_dir_path}")
    print(f"Output DuckDB Path: {output_dir_path}")
    print(f"Processing {args.num_images} images.")
    print(f"---------------------")

    # --- Database Setup ---
    with duckdb.connect(database = str(db_path), read_only=False) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS cloudiness_results (
                unique_id VARCHAR PRIMARY KEY,
                cloudiness_index FLOAT,
                image_path VARCHAR
            );
        """)
        processed_ids = set(row[0] for row in conn.execute("SELECT unique_id FROM cloudiness_results").fetchall())
    print(f"Database initialized. Found {len(processed_ids)} already processed images.")

    # --- Image Path gathering and Filtering ---

    image_paths_to_process = [ 
        p for p in get_all_image_paths(image_dir_path) if p.stem not in processed_ids
    ]

    random.seed(42)  # Set a fixed seed for reproducibility
    random.shuffle(image_paths_to_process)  # Shuffle the list to ensure random selection

    if not image_paths_to_process:
        print("No new images to process.")
        return

    # Take a subset of images for the test run
    test_images = image_paths_to_process[:args.num_images]
    print(f"Found {len(image_paths_to_process)} unprocessed images. Selecting {len(test_images)} for this run.")

    # --- Limit concurrent requests ---

    semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)

    async def process_with_semaphore(session, image_path):
        async with semaphore:
            # Use partial to pass the now-dynamic arguments
            task_func = partial(process_image_vllm, 
                                vllm_api_url=vllm_api_url, 
                                db_path=db_path, 
                                error_log_path=error_log_path, 
                                model_name_for_api=model_name_for_api)
            
            return await task_func(session, image_path)
    # --- Async concurrent processing ---

    async with aiohttp.ClientSession() as session:
        tasks = [process_with_semaphore(session, path) for path in test_images]

        # use tqdm to show progress

        await tqdm.gather(*tasks, desc="Submitting requests to vLLM", total=len(test_images))

        print("Image processing completed.")

if __name__ == "__main__":
    asyncio.run(main())
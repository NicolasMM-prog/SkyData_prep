""" 
1. Start Ollama 

2. Extract random image from database of frames 

start ollama / llm running framework --> load model in framework
                                     --> iteratively get random picture from database + prompt model with picture 
                                     --> extract cloudiness index from answer 
                                     --> write date + cloudiness index to csv file 
"""  

import random
import duckdb
import csv
import re
import time 
import threading 

from tqdm import tqdm
from ollama import chat
from ollama import ChatResponse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from functools import partial


MODEL_NAME = "gemma3"
MAX_WORKERS = 8  # Adjust based on HPC CPU and Ollama server capabilities
RETRY_ATTEMPTS = 3

DB_ROOT = Path(r"/scratch/leuven/376/vsc37618")
OUTPUT_ROOT = DB_ROOT.parent
DB_PATH = OUTPUT_ROOT / f"{MODEL_NAME}_cloudiness_results.duckdb"

ERROR_LOG_LOCK = threading.Lock()

def log_error(message: str):
    """
    Log an error message to a centralized log file.
    """
    error_log_path = OUTPUT_ROOT / f"{MODEL_NAME}_image_processing_errors.log"
    with ERROR_LOG_LOCK:
        with error_log_path.open("a") as log_file:
            log_file.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n\n")


#### ONLY EXTRACTING IMAGES FROM THE DATABASE THAT ARE VALID - CROSS CHECK WITH missing_and_erroneous_data file ####

def get_all_image_paths(db_root: Path) -> list[Path]:

    """
    Recursively collect all .jpg image paths from the database

    """
    print(f"Searching for images in {db_root}...")
    paths = list(db_root.rglob("*.jpg"))
    print(f"Found {len(paths)} images in {db_root}")
    return paths


def prompt_llm_with_image(image_path: Path) -> str | None:
    """
    Prompt LLM on VSC with a given image and return the answer 
    """

    prompt = f"""
        You are a weather analysis expert specializing in judging the cloudiness of the sky based on fisheye sky camera footage. 
        Your task is to determine the cloudiness index (a whole number between 0 and 100) for each image. 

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

    for attempt in range(RETRY_ATTEMPTS):
        try:
            # Call the LLM with the image
            response = chat(
                model=MODEL_NAME,  
                messages=
                [{
                    "role": "user",
                    "content": prompt,
                    "images": [str(image_path)]
                }]
            )
            return response.message.content
        
        except Exception as e:
            if attempt < RETRY_ATTEMPTS - 1:
                time.sleep(2 ** attempt)  # Exponential backoff
            else:
                log_error(f"Failed to get response from LLM for {image_path}: {e}", output_root)
                return None





def extract_cloudiness_index(answer: str | None, image_path: Path) -> float | None:
    """
    Extract a number between 0 and 100 from the answer text.
    Returns None if no valid number is found.
    """

    if not answer: 
        log_error(f"Failed to get response from LLM for {image_path}: {e}", output_root)
        return None
    if "N/A" in answer:
        log_error(f"Extracted cloudiness index of image at {image_path} is N/A", output_root)
        return None 
    
    match = re.search(r'\b(\d{1,2}|100)(?:\.\d+)?\b', answer)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            log_error(f"Failed to convert extracted cloudiness index of image at {image_path} to float: {match.group(1)}", output_root)
    return None

# ------------------------------------
# Main Processing function 
# ------------------------------------

def process_and_write_image_to_db(image_path: Path, db_path: Path):
    """
    A worked function for each thread processes one image and writes the result directly to duckDB. 
    Each thread manages its own database connection.
    """
    try:
        unique_id = image_path.stem
    except Exception as e:
        log_error(f"Failed to extract unique_id from path: {image_path} | Error: {e}", output_root)
        unique_id = "Unknown"

    try:
        answer = prompt_llm_with_image(image_path)
    except Exception as e:
        answer = ""
        log_error(f"Error prompting LLM for {image_path}: {e}", output_root)

    cloudiness_index = extract_cloudiness_index(answer,image_path)
    if cloudiness_index is None:
        cloudiness_index = "N/A"
        log_error(f"Failed to extract cloudiness index from LLM answer for {image_path}. Answer was: {answer}", output_root)



    return {
        "unique_id": unique_id,
        "cloudiness_index": cloudiness_index,
        "image_path": str(image_path)
    }

    
def main(): 
    db_root = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output")
    output_root = db_root.parent
    output_csv = output_root / f"{MODEL_NAME}_cloudiness_results.csv"

    image_paths = get_all_image_paths(db_root)
    if not image_paths:
        log_error(f"Error: Cannot find images at location {db_root} .", output_root)
        print(f"Cannot find images at location {db_root}")
        return

    random.shuffle(image_paths)


    csv_exists = output_csv.exists()
    csv_lock = threading.Lock()
    
    results_batch = []

    with output_csv.open("a", newline="") as csvfile:
        fieldnames = ["unique_id", "cloudiness_index"]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        if not csv_exists:
            writer.writeheader()



        def thread_worker(image_path):
            result = process_image(image_path, output_root)
            results_batch.append(result)
            if len(results_batch) >= CSV_WRITE_BATCH_SIZE:
                with csv_lock:
                    for res in results_batch:
                        writer.writerow({'unique_id': res[0], 'cloudiness_index': res[1]})

                    print(f"Processed {len(results_batch)} images | Unique ID: {result['unique_id']} | Cloudiness: {result['cloudiness_index']}")
                    results_batch.clear()
            return result

        # Adjust max_workers as needed for your hardware and Ollama server
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            list(tqdm(executor.map(thread_worker, image_paths), total=len(image_paths), desc="Processing images"))

        if results_batch:
            with csv_lock:
                for res in results_batch:
                    writer.writerow({'unique_id': res[0], 'cloudiness_index': res[1]})

if __name__ == "__main__":
    main()
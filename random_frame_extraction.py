""" 
1. Start Ollama 

2. Extract random image from database of frames 

start ollama / llm running framework --> load model in framework
                                     --> iteratively get random picture from database + prompt model with picture 
                                     --> extract cloudiness index from answer 
                                     --> write date + cloudiness index to csv file 
"""  

import random
import csv
import re
import threading 
from ollama import chat
from ollama import ChatResponse
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed


MAX_WORKERS = 8  # Adjust based on HPC CPU and Ollama server capabilities

def log_error(message: str, output_root: Path):
    """
    Log an error message to a centralized log file.
    """
    error_log_path = output_root / "Image_processing_errors.log"
    with threading.Lock(), error_log_path.open("a") as log_file:
        log_file.write(message + "\n\n")


#### ONLY EXTRACTING IMAGES FROM THE DATABASE THAT ARE VALID - CROSS CHECK WITH missing_and_erroneous_data file ####

def get_all_image_paths(db_root: Path) -> list:

    """
    Recursively collect all .jpg image paths from the database

    """
    return list(db_root.rglob("*.jpg"))


def prompt_llm_with_image(image_path: Path) -> str:
    """
    Prompt LLM on VSC with a given image and return the answer 
    """

    prompt = """ 
    
    You are a weather analysis expert that can judge the weather conditions on a certain day based on sky camera footage. 
    For this reason, you are tasked with judging the cloudiness of the sky on a certain day by giving a cloudiness index to images of the sky of a certain point in time. 
    These images were taken with a fisheye lens looking upwards to the sky, capturing as much of the sky as possible.
    The pictures you are given are JPG images with a unique filename (YYYYMMDD_HH_MM.jpg) that correspond to the exact year, date, hour and minute the frame was taken
    (e.g. 20190122_08_04 corresponds to a picture taken on 22/01/2019 at time 08:04).
    Your answer to the image should be formatted in the following way: 

    "FILENAME_OF_PICTURE": "CLOUDINESS INDEX" 

    For example: 20190122_08_04: 65

    Now analyze the image you are given and rate the cloudiness for the timestamp given. Answer ONLY THIS and NOTHING ELSE.

    """

    response = chat(
        model="gemma3",  
        messages=[{
            "role": "user",
            "content": prompt,
            "images": [str(image_path)]
        }]
    )
    return response.message.content




def extract_cloudiness_index(answer: str) -> float:
    """
    Extract a number between 0 and 100 from the answer text.
    Returns None if no valid number is found.
    """
    match = re.search(r"([0-100](?:\.\d+)?)", answer)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None

# ------------------------------------
# Main Processing function 
# ------------------------------------

def process_image(image_path, output_root):
    """
    Process a single image: prompt LLM and extract cloudiness index.
    Returns a dict for CSV writing.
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

    cloudiness_index = extract_cloudiness_index(answer)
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
    output_csv = output_root / "cloudiness_results.csv"

    image_paths = get_all_image_paths(db_root)
    if not image_paths:
        log_error(f"Error: Cannot find images at location {db_root} .", output_root)
        print(f"Cannot find images at location {db_root}")
        return

    random.shuffle(image_paths)
    csv_exists = output_csv.exists()
    csv_lock = threading.Lock()

    with output_csv.open("a", newline="") as csvfile:
        fieldnames = ["unique_id", "cloudiness_index", "image_path"]
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        if not csv_exists:
            writer.writeheader()

        def thread_worker(image_path):
            result = process_image(image_path, output_root)
            with csv_lock:
                writer.writerow(result)
            print(f"Processed {result['image_path']} | Unique ID: {result['unique_id']} | Cloudiness: {result['cloudiness_index']}")
            return result

        # Adjust max_workers as needed for your hardware and Ollama server
        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as executor:
            list(executor.map(thread_worker, image_paths))

if __name__ == "__main__":
    main()
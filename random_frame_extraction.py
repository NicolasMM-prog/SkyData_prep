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
from ollama import chat
from ollama import ChatResponse
from pathlib import Path


def log_error(message: str, output_root: Path):
    """
    Log an error message to a centralized log file.
    """
    error_log_path = output_root / "Image_processing_errors.log"
    with error_log_path.open("a") as log_file:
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
    
def main(): 

    db_root = db_root = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output")
    output_root = db_root.parent # log file is written to Data folder
    output_csv = output_root/ "cloudiness_results.csv"

    image_paths = get_all_image_paths(db_root)

    if not image_paths:
        log_error(f"Error: Cannot find images at location {db_root} .",output_root)
        print(f"Cannot find images at location {db_root}")
        return

    csv_exists = output_csv.exists()

    with output_csv.open("a", newline = "") as csvfile:
        fieldnames = ["unique_id","cloudiness_index","image_path"]
        writer = csv.Dictwriter(csvfile,fieldnames = fieldnames)

        if not csv_exists:
            writer.writeheader() # writes the first row with the column names into the csv file 

    #shuffle list of images randomly

    random.shuffle(image_paths)

    for image_path in image_paths: 

        # Extract date from the folder structure
        # Assuming structure is: ROOT/YYYYMMDD/HH/unique_filename.jpg
        try: 
            unique_id = image_path.stem # path stem = unique_filename

        except Exception as e:
            answer = "Unknown image id"
            log_error(f"Failed to extract unique_id from path: {image_path} | Error: {e}", output_root)
            print(f"Failed to extract unique id from path:{image_path}")

        try: 
            answer = prompt_llm_with_image(image_path)
        except Exception as e: 
            answer = ""
            log_error(f"Error prompting LLM for {image_path}: {e}", output_root)
        
        # Extract cloudiness
        cloudiness_index = extract_cloudiness_index(answer)
        if cloudiness_index is None:
            cloudiness_index = "N/A"
            log_error(f"Failed to extract cloudiness index from LLM answer for {image_path}. Answer was: {answer}", output_root)

        # Write to CSV
        writer.writerow({
            "unique_id": unique_id,
            "cloudiness_index": cloudiness_index,
            "image_path": str(image_path)
        })
        
        print(f"Processed {image_path} | Unique ID: {unique_id} | Cloudiness: {cloudiness_index}")


if __name__ == "__main__":
    main()
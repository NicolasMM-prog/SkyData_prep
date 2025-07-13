import os
import csv
import cv2
import random
import numpy as np
import time 
from datetime import datetime 
from tqdm import tqdm
from pathlib import Path
from multiprocessing import Pool, cpu_count
from collections import Counter

ROOT_INPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\testdata")     
ROOT_OUTPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output")       
FRAME_SIZE = (896, 896)  # Original size is                   
VALID_VIDEO_EXTENSIONS = (".mp4",)  # Note the comma for a single-element tuple
NUM_WORKERS = max(1, 7)
EXPECTED_HOURS = [f"{h:02d}" for h in range(5, 20)]  # 05 to 19
EXPECTED_MINUTES = [f"{m:02d}.mp4" for m in range(60)]  # 00.mp4 to 59.mp4


### TO DO ### 

"""
1. Add erroneous data to csv file to catch all frames that are missing and should not be processed when running throught dataset  + Extract greyscale frames and save to csv file

2. Write code that randomly samples database of frames and passes this to LLM

3. Write code that extracts cloudiness index from LLM response and links this to image, saving to csv file 

4. Average cloudiness index over 15 minute intervals 

5. Plot cloudiness index vs solar generation
"""

# --- HELPER FUNCTIONS --- 

def remove_empty_folders(root: Path):
    """
    Recursively remove empty folders under the given root.
    """
    for dirpath, dirnames, filenames in os.walk(root, topdown=False):
        path = Path(dirpath)
        # Remove folder if it contains no files and no subfolders
        if not any(path.iterdir()):
            path.rmdir()

def get_expected_hours_for_date(date_str: str) -> list[str]:
    """
    Returns the list of expected hour strings (e.g., ['05', ..., '19']) 
    based on the date. Format: 'YYYYMMDD'.
    Belgium DST: last Sunday of March to last Sunday of October (inclusive start, exclusive end)
    Summer: 05-19, Winter: 07-17
    """
    from datetime import datetime, timedelta

    def last_sunday(year, month):
        # Find the last day of the month
        last_day = datetime(year, month + 1, 1) - timedelta(days=1) if month < 12 else datetime(year, 12, 31)
        # Subtract days to get to Sunday
        return last_day - timedelta(days=last_day.weekday() + 1 if last_day.weekday() != 6 else 0)

    date = datetime.strptime(date_str, "%Y%m%d")
    year = date.year

    # Calculate last Sundays
    last_sunday_march = last_sunday(year, 3)
    last_sunday_october = last_sunday(year, 10)

    if last_sunday_march <= date < last_sunday_october:
        # Summer time: last Sunday of March to last Sunday of October
        return [f"{h:02d}" for h in range(5, 20)]  # 05 to 19
    else:
        # Winter time: last Sunday of October to last Sunday of March
        return [f"{h:02d}" for h in range(7, 18)]  # 07 to 17
    
def get_unique_basename(rel_video_path: Path) -> str:


    """
    Get unique base name like YYYYMMDD_HH_MM (without extension)
    """
    date = rel_video_path.parts[0]
    hour = rel_video_path.parts[1]
    minute = rel_video_path.stem.zfill(2)
    return f"{date}_{hour}_{minute}"

# --- Timing of the script execution --

def process_video_with_timer(rel_video_path: Path) -> tuple[str, float]:
    """
    Process a single video and return result + processing time
    """
    start_time = time.perf_counter()
    result = process_video(rel_video_path)
    end_time = time.perf_counter()
    
    processing_time = end_time - start_time
    return result, processing_time

def estimate_total_time(video_paths: list, sample_size: int = 10):
    """
    Process a small sample and estimate total processing time
    """
    print(f"Testing {sample_size} videos to estimate total processing time...")
    
    sample_videos = video_paths[:sample_size]
    total_sample_time = 0
    successful_count = 0
    
    for i, video_path in enumerate(sample_videos):
        result, processing_time = process_video_with_timer(video_path)
        total_sample_time += processing_time
        
        if result == "success":
            successful_count += 1
        
        print(f"Video {i+1}/{sample_size}: {processing_time:.3f}s - {result}")
    
    avg_time_per_video = total_sample_time / sample_size
    total_videos = len(video_paths)
    
    # Estimate total time for all videos
    estimated_total_seconds = avg_time_per_video * total_videos
    estimated_hours = estimated_total_seconds / 3600
    
    # With multiprocessing
    estimated_with_multiprocessing = estimated_total_seconds / NUM_WORKERS
    estimated_hours_mp = estimated_with_multiprocessing / 3600
    
    print(f"\n=== Timing Results ===")
    print(f"Average time per video: {avg_time_per_video:.3f} seconds")
    print(f"Total videos to process: {total_videos}")
    print(f"Success rate in sample: {successful_count}/{sample_size} ({successful_count/sample_size*100:.1f}%)")
    print(f"\nEstimated total time:")
    print(f"  Sequential: {estimated_hours:.2f} hours")
    print(f"  With {NUM_WORKERS} workers: {estimated_hours_mp:.2f} hours")
    
    return avg_time_per_video

    
    
#### SANITY CHECKS AND ERROR LOGGING #####

def log_error(message: str, root: Path):
    log_path = root / "frame_extraction_errors.log"
    with log_path.open("a") as log_file:
        log_file.write(message + "\n\n")

def is_valid_video(total_frames) -> bool:
    return total_frames >= 3  # Notice that I here decide to only accept videos with more than 3 frames

def is_valid_frame(frame) -> bool:
    return frame is not None and frame.size > 0

def is_correct_size(image, expected_size=(896, 896)) -> bool:
    return image.shape[0] == expected_size[0] and image.shape[1] == expected_size[1]

def is_greyscale(image) -> bool:
    """
    Check if an image is greyscale by verifying if all three color channels are identical.
    """
    if len(image.shape) < 3 or image.shape[2] != 3: # check if image is 3D and has 3 channels (Third dimension are colour channelsRGB)
        return True  
    return (image[..., 0] == image[..., 1]).all() and (image[..., 1] == image[..., 2]).all()

def check_video_completeness(root_input: Path, output_csv: Path):
    """
    Checks whether on a specific date, all recorded hours are present depending on summer/winter time aswell as all one minute video files.
    Logs only the missing minutes, missing hours are implicitly logged if all minutes are missing.
    """

    missing_records = []

    for date_dir in sorted(root_input.iterdir()):
        if not date_dir.is_dir() or not date_dir.name.isdigit() or len(date_dir.name) != 8:
            log_error(f"Folder {date_dir} is not valid.",ROOT_OUTPUT)
            continue  # Skip invalid folders

        
        expected_hours = get_expected_hours_for_date(date_dir.name)
        
        # Check for missing minute files in existing hours
        for hour in expected_hours:
            hour_path = date_dir / hour
            if hour_path.exists() and hour_path.is_dir():
                existing_minutes = [f.name for f in hour_path.glob("*.mp4")]
            else:
                existing_minutes = []  # If hour folder doesn't exist, all minutes are missing

            missing_minutes = sorted(set(EXPECTED_MINUTES) - set(existing_minutes))

            if missing_minutes:
                log_error(f"[Missing Minutes] {date_dir.name}/{hour}: {', '.join(missing_minutes)}",ROOT_OUTPUT)
                for minute in missing_minutes:
                    base_name = get_unique_basename(Path(f"{date_dir.name}/{hour}/{minute}"))
                    missing_records.append({
                        "unique_id": base_name, 
                        "date": date_dir.name, 
                        "hour": hour, 
                        "minute": minute, 
                        "type": "missing_minute"})
      
        
    # Write out the missing entries to CSV
    if missing_records:
        with output_csv.open("w", newline="") as csvfile:
            fieldnames = ["unique_id", "date", "hour", "minute", "type"]
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            writer.writeheader()
            for entry in missing_records:
                writer.writerow(entry)


    log_error("Video completeness check completed.", ROOT_OUTPUT)

### IMPLEMENTATION ####

def get_all_video_paths():
    """
    Walk through ROOT_INPUT and collect valid video files that are inside
    8-digit date folders, and under hour subfolders like '05', '06', ..., '19'.
    """
    all_videos = []
    

    for root, dirs, files in os.walk(ROOT_INPUT):
        root_path = Path(root)

        parts = root_path.relative_to(ROOT_INPUT).parts
        # Folder structure: ROOT_INPUT / date / hour
        if len(parts) != 2:
            continue

        date_folder, hour_folder = parts
        if not (date_folder.isdigit() and len(date_folder) == 8):
            continue
        if not (hour_folder.isdigit() and 5 <= int(hour_folder) <= 19):
            continue

        for file in files:
            if file.lower().endswith(VALID_VIDEO_EXTENSIONS):
                full_path = root_path / file
                rel_path = full_path.relative_to(ROOT_INPUT)
                all_videos.append(rel_path)

    return sorted(all_videos)

def is_done(rel_video_path: Path) -> bool:
    """
    Check if the .done flag exists for this video based on unique name, indicating it was processed.
    """
    base_name = get_unique_basename(rel_video_path)
    done_file = ROOT_OUTPUT / rel_video_path.parts[0] / rel_video_path.parts[1] / f"{base_name}.done"
    return done_file.exists()

def mark_as_done(rel_video_path: Path):
    """
    Create a .done flag file to mark a video as processed.
    """
    base_name = get_unique_basename(rel_video_path)
    done_file = ROOT_OUTPUT / rel_video_path.parts[0] / rel_video_path.parts[1] / f"{base_name}.done"
    done_file.parent.mkdir(parents=True, exist_ok=True)

def process_video(rel_video_path: Path) -> str:
    """
    Input: Path object rel_video_path 

    Process a single video: extract a random frame, downsample, save as JPG
    with a unique filename (YYYYMMDD_HH_MM.jpg), and mark it as done.
    """

    if is_done(rel_video_path):
        return "skipped"

    input_path = ROOT_INPUT / rel_video_path
    

    try:
        base_name = get_unique_basename(rel_video_path) # YYYYMMDD_HH_MM
        date, hour, minute = base_name.split("_") # YYYYMMDD_HH_MM -> YYYYMMDD, HH, MM
    except Exception as e: 
        log_error(f"[Warning] Error parsing path {input_path}: {e}",ROOT_INPUT)
        return f"[Warning] Error parsing path {input_path}"

        #unique filename: 20210215_08_01.jpg
    
    unique_filename = f"{base_name}.jpg"

    output_image_path = ROOT_OUTPUT / date / hour / unique_filename

    output_image_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        cap = cv2.VideoCapture(str(input_path)) 

        if not cap.isOpened():
            log_error(f"[Warning] Failed on reading video: {input_path} cannot be opened",ROOT_OUTPUT)
            return f"[Warning] Failed on reading video: {input_path} cannot be opened"

        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)

        if total_frames in [float("inf"), -1.0]: # checks whether OpenCV returned either -1 or +infinity, both are corrupted values
            log_error(f"[Warning] OpenCV Error: corrupted float for frame at {input_path}",ROOT_INPUT)
            return f"[Warning] OpenCV Error: corrupted float for frame at {input_path}"

        total_frames = int(total_frames) # cast immediately to int for processing

        # Check if the video has a valid number of frames
        if not is_valid_video(total_frames):
            cap.release()
            log_error(f"[Warning] Failed on invalid video: {input_path} contains too few frames or is otherwise invalid",ROOT_OUTPUT)
            return f"[Warning] Failed on invalid video: {input_path} contains too few frames or is otherwise invalid"

        # Choose a random frame index
        rand_frame = random.randint(1, total_frames - 1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, rand_frame)

        ret, frame = cap.read() # ret = boolean that returns true if the frame is available 
                                # frame = image array vector captured based on the default frames per second defined
        cap.release()
        
        # Check if the frame was read correctly
        if ret is None: 
            log_error(f"[Warning] Failed to read frame from {input_path}. ret is None.",ROOT_OUTPUT)
            return f"[Warning] Failed to read frame from {input_path}. ret is None."
        
        # Check if the frame is valid        
        elif not is_valid_frame(frame):
            log_error(f"[Warning] Failed to read frame from {input_path}. Frame invalid.",ROOT_OUTPUT)
            return f"[Warning] Failed to read frame from {input_path}. Frame invalid."
        
        # Check if the frame is greyscale
        if is_greyscale(frame):
            log_error(f"[Warning] Greyscale frame detected in {input_path}.", ROOT_OUTPUT)
            with (ROOT_OUTPUT / "missing_and_erroneous_data.csv").open("a", newline="") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow([base_name, date, hour, minute, "greyscale"])
            return f"[Warning] Greyscale frame detected in {input_path}."



        # Resize using Lanczos interpolation
        resized = cv2.resize(frame, FRAME_SIZE, interpolation=cv2.INTER_LANCZOS4)

        #Check if the resized image is of the correct size
        if not is_correct_size(resized,FRAME_SIZE):
            log_error(f"[Warning] Failed to resize image from {input_path}",ROOT_OUTPUT)
            return f"[Warning] Failed to resize image from {input_path}"

        # Save the image as JPG with quality 95
        cv2.imwrite(str(output_image_path), resized, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        mark_as_done(rel_video_path)
        return "success"

    except Exception as e:
        log_error(f"Failed on {e}: Exception Error at file {input_path}",ROOT_OUTPUT)
        return f"Exception Error at {input_path}"
    

    #### MAIN ######

if __name__ == "__main__":

    missing_data_csv = ROOT_OUTPUT / "missing_and_erroneous_data.csv"
    check_video_completeness(ROOT_INPUT,missing_data_csv)

    print(f"Missing data CSV generated at: {missing_data_csv}")

    video_paths = get_all_video_paths()

    print(f"Found {len(video_paths)} video files.")
    if video_paths:
        avg_time = estimate_total_time(video_paths, sample_size=10)
        print(f"\nBased on the sample, full processing will take approximately {avg_time * len(video_paths) / NUM_WORKERS / 3600:.2f} hours")
        print("Example video path:", video_paths[0])
    
    with Pool(processes=NUM_WORKERS) as pool:
        results = list(
            tqdm(
                pool.imap_unordered(process_video, video_paths),
                total=len(video_paths),
                desc="Processing videos",
            )
        )
    
    summary = Counter(results)
    print("\nSummary:")
    for status, count in summary.items():
        print(f"{status}: {count}")

    # Cleanup: remove empty folders in the output directory
    remove_empty_folders(ROOT_OUTPUT)
    print("Empty folders removed from output directory.")

"""
This script performs local frame extraction from a structured set of `.mp4` video files, organized by date and hour (e.g., ROOT_INPUT/YYYYMMDD/HH/*.mp4).

The main workflow includes:

1. Video completeness check: Verifies that each expected date/hour/minute combination is present based on Belgian daylight saving rules.
2. Frame extraction: For each video, a random frame is selected, validated (non-greyscale, correct size), resized to a fixed resolution (896x896), and saved as a `.jpg` image.
3. Metadata and logging: Missing or problematic files (e.g., greyscale frames, unreadable videos) are logged, and each successfully processed video is flagged with a `.done` file.
4. Timing and estimation: A timing sample estimates total processing time with and without multiprocessing.
5. Parallel processing: Videos are processed in parallel using Python's `multiprocessing.Pool`.

This version was developed for local testing and prototyping and is not used in HPC environments because 
it assumes direct access to the full input/output file structure without staging or distributed I/O. 
All paths and processing are performed directly on disk, making it unsuitable for clustered or networked environments where local copies or job-based isolation are required.
"""


import os
import csv
import cv2
import random
import time 
from tqdm import tqdm
from pathlib import Path
from multiprocessing import Pool
from collections import Counter

ROOT_INPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\testdata")     
ROOT_OUTPUT = Path(r"C:\Universiteit\Burgie 2024 - 2025\Work\LLM work\Data\test_output")       
FRAME_SIZE = (2944, 2944)  # Original size is 2944x2944, but we resize to 896x896              
VALID_VIDEO_EXTENSIONS = (".mp4",)  # Note the comma for a single-element tuple
NUM_WORKERS = max(1, 7)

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

def log_event(message: str, root: Path, level: str = "ERROR"):
    """
    Logs a message to the event log with a timestamp and a specified level.
    Levels: INFO, WARNING, ERROR.
    """
    log_path = root / "frame_extraction_events.log"
    timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with log_path.open("a", encoding='utf-8') as log_file:
        log_file.write(f"{timestamp} [{level.upper()}] {message}\n")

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
            log_event(f"Skipping invalid folder in root: {date_dir.name}", ROOT_OUTPUT, level="WARNING")
            continue  # Skip invalid folders

        for hour_path in date_dir.iterdir():
            # Ensure the path is a directory and conforms to the 'HH' format
            if not (hour_path.is_dir() and hour_path.name.isdigit() and len(hour_path.name) == 2):
                continue
            
            hour = hour_path.name
        
        
        # Check for missing minute files in existing hours
            existing_minutes = {f.name for f in hour_path.glob("*.mp4") if f.is_file() and f.name.endswith(".mp4")}
            expected_minutes_set = {f"{m:02d}.mp4" for m in range(60)}

            missing_minutes = sorted(list(expected_minutes_set - existing_minutes))

            if missing_minutes:
                log_event(f"Missing minutes in {date_dir.name}/{hour}: {', '.join(missing_minutes)}", ROOT_OUTPUT, level="INFO")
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


    log_event("Video completeness check finished.", ROOT_OUTPUT, level="INFO")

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
    done_file.touch()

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
        log_event(f"Could not parse path {input_path}: {e}", ROOT_OUTPUT, level="ERROR")
        return f"[Warning] Error parsing path {input_path}"

        #unique filename: 20210215_08_01.jpg
    
    unique_filename = f"{base_name}.jpg"
    output_image_path = ROOT_OUTPUT / date / hour / unique_filename
    output_image_path.parent.mkdir(parents=True, exist_ok=True)

    try:
        cap = cv2.VideoCapture(str(input_path)) 

        if not cap.isOpened():
            log_event(f"Could not open video file: {input_path}", ROOT_OUTPUT, level="WARNING")
            return f"[Warning] Failed on reading video: {input_path} cannot be opened"

        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)

        if total_frames in [float("inf"), -1.0]: # checks whether OpenCV returned either -1 or +infinity, both are corrupted values
            log_event(f"Video has too few frames (<3): {input_path}", ROOT_OUTPUT, level="WARNING")
            return f"[Warning] OpenCV Error: corrupted float for frame at {input_path}"

        total_frames = int(total_frames) # cast immediately to int for processing

        # Check if the video has a valid number of frames
        if not is_valid_video(total_frames):
            cap.release()
            log_event(f"Video has too few frames (<3): {input_path}", ROOT_OUTPUT, level="WARNING")
            return "invalid_video_frames"

        # Choose a random frame index
        rand_frame = random.randint(1, total_frames - 1)
        cap.set(cv2.CAP_PROP_POS_FRAMES, rand_frame)

        ret, frame = cap.read() # ret = boolean that returns true if the frame is available 
                                # frame = image array vector captured based on the default frames per second defined
        cap.release()
        
        # Check if the frame is valid        
        if not ret or not is_valid_frame(frame):
            log_event(f"Failed to read a valid frame from: {input_path}", ROOT_OUTPUT, level="WARNING")
            return "frame_read_failed"
        
        # Check if the frame is greyscale
        if is_greyscale(frame):
            log_event(f"Greyscale frame detected and skipped: {input_path}", ROOT_OUTPUT, level="WARNING")
            with (ROOT_OUTPUT / "missing_and_erroneous_data.csv").open("a", newline="") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow([base_name, date, hour, minute, "greyscale"])
            return "greyscale_detected"



        # If frame does not match the native resolution, resize it to it 
        if frame.shape[:2] != FRAME_SIZE:
            log_event(f"Resizing frame for {input_path} from {frame.shape[:2]} to {FRAME_SIZE}", ROOT_OUTPUT, level="INFO")
            resized_frame = cv2.resize(frame, FRAME_SIZE, interpolation=cv2.INTER_LANCZOS4)
        else:
            resized_frame = frame

        #Check if the resized image is of the correct size
        if not is_correct_size(resized_frame, FRAME_SIZE):
            log_event(f"Post-resize check failed. Image is {resized_frame.shape[:2]}, expected {FRAME_SIZE} for {input_path}", ROOT_OUTPUT, level="ERROR")
            return "resize_failed"

        # Save the image as JPG with quality 95
        cv2.imwrite(str(output_image_path), resized_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        mark_as_done(rel_video_path)
        return "success"

    except Exception as e:
        log_event(f"Unhandled exception for {input_path}: {e}", ROOT_OUTPUT, level="ERROR")
        return "exception_error"
    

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
    print("\n--- Processing Summary ---")

    for status, count in summary.items():
        print(f"{status}: {count}")

    # Cleanup: remove empty folders in the output directory
    remove_empty_folders(ROOT_OUTPUT)
    print("Empty folders removed from output directory.")

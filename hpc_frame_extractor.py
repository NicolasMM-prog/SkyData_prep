"""
HPC Video Processing with Local SSD Staging
=========================================== `

This script processes videos in chunks on HPC nodes with local SSD staging.
Each node:

1. Copies a chunk of videos from Lustre (/scratch) to local SSD
2. Processes videos using all available cores
3. Copies results back to Lustre
4. Cleans up local storage

Usage:
    python process_videos_hpc.py --chunk-id=0 --total-chunks=40
"""

import os
import shutil
import csv
import cv2
import random
import numpy as np
import argparse
import subprocess
import time

from collections import Counter
from pathlib import Path
from multiprocessing import Pool, cpu_count
from functools import partial
from tqdm import tqdm

VSC_SCRATCH_PATH_STR = os.environ.get('VSC_SCRATCH', './scratch')
VSC_SCRATCH_PATH = Path(VSC_SCRATCH_PATH_STR)

# Configuration 
SCRATCH_INPUT = VSC_SCRATCH_PATH / "input_videos"

TMPDIR_PATH_STR = os.environ.get('TMPDIR', './tmp')
BASE_TMP_DIR = Path(TMPDIR_PATH_STR)

SLURM_JOB_ID = os.environ.get('SLURM_JOB_ID', 'local_run')
LOCAL_WORK_DIR = BASE_TMP_DIR / f"video_processing_{SLURM_JOB_ID}"

FRAME_SIZE = (2944,2944) # Extract at native resolution

VALID_VIDEO_EXTENSIONS = (".mp4",)  # Note the comma for a single-element tuple
NUM_COPY_RETRIES = 3
DELAY_BETWEEN_COPY_RETRIES = 5  # seconds
MAX_FRAME_INDEX = 59  # Maximum frame index to extract (0-based)
# --- VALIDATION AND HELPER FUNCTIONS --- 

def get_unique_basename(rel_video_path: Path) -> str:

    """
    Get unique base name like YYYYMMDD_HH_MM (without extension)
    """
    date = rel_video_path.parts[0]
    hour = rel_video_path.parts[1]
    minute = rel_video_path.stem.zfill(2)
    return f"{date}_{hour}_{minute}"

def is_valid_video(total_frames) -> bool:
    return total_frames >= 3  # Notice that I here decide to only accept videos with more than 3 frames

def is_valid_frame(frame) -> bool:
    return frame is not None and frame.size > 0

def is_correct_size(image, expected_size) -> bool:
    return image.shape[0] == expected_size[0] and image.shape[1] == expected_size[1]

def is_greyscale(image) -> bool:
    """
    Check if an image is greyscale by verifying if all three color channels are identical.
    """
    if len(image.shape) < 3 or image.shape[2] != 3: # check if image is 3D and has 3 channels (Third dimension are colour channelsRGB)
        return True  
    return (image[..., 0] == image[..., 1]).all() and (image[..., 1] == image[..., 2]).all()

def copy_with_retries(src, dst, retries=NUM_COPY_RETRIES, delay=DELAY_BETWEEN_COPY_RETRIES):
    """Tries to copy a file, retrying on failure."""
    for attempt in range(retries):
        try:
            # Ensure parent directory exists
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            return True # Success
        except Exception as e:
            if attempt < retries - 1:
                print(f"Warning: Copy failed for {src} (attempt {attempt+1}/{retries}). Retrying in {delay}s...")
                time.sleep(delay)
            else:
                # Log the final failure after all retries are exhausted
                print(f"Error: Final copy attempt failed for {src}: {e}")
                return False # Final failure


# =========================================
#  HPC Staging and Execution Functions  
# =========================================


def setup_local_workspace():
    """Create a clean local workspace on the node's SSD."""
    local_input = LOCAL_WORK_DIR / "input"
    local_output = LOCAL_WORK_DIR / "output"

    if LOCAL_WORK_DIR.exists():
        shutil.rmtree(LOCAL_WORK_DIR)  # Clean up previous run

    LOCAL_WORK_DIR.mkdir(parents=True, exist_ok=True)

    local_input = LOCAL_WORK_DIR / "input"
    local_output = LOCAL_WORK_DIR / "output"

    local_input.mkdir(parents=True)
    local_output.mkdir(parents=True)

    return local_input, local_output


def get_video_chunk(chunk_id: int, total_chunks: int, all_videos_file: Path):

    """
    Reads the master list of videos and returns the portion for this chunk.

    Here, all_videos_file is a text file with one video path per line, instead of a list.
    The result is that the whole list is not loaded into memory, but only the relevant chunk.
    """

    with open(all_videos_file, 'r') as f:
        all_videos_list = [Path(line.strip()) for line in f]

    chunk_size = (len(all_videos_list) + total_chunks - 1) // total_chunks  # Ceiling division
    start_idx = chunk_id * chunk_size
    end_idx = start_idx + chunk_size

    print(f"DEBUG_GET_CHUNK: Total files={len(all_videos_list)}, Calculated chunk_size={chunk_size}")
    print(f"DEBUG_GET_CHUNK: Calculated start_idx={start_idx}, end_idx={end_idx}")

    return all_videos_list[start_idx:end_idx]


# Function copies videos from scratch storage to local SSD

def copy_videos_to_local(video_chunk: list, local_input: Path, scratch_input: Path):
    """
    Copy videos from Lustre to local SSD
    
    This uses rsync for efficient copying with progress tracking
    """
    print(f"Copying {len(video_chunk)} videos to local SSD...")
    
    # Create directory structure on local SSD
    for rel_video_path in video_chunk:
        local_video_path = local_input / rel_video_path
        local_video_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Copy files (could parallelize this further if needed)
    failed_copies = []
    
    for rel_video_path in tqdm(video_chunk, desc="Copying videos to local SSD..."):
        src = scratch_input / rel_video_path
        dst = local_input / rel_video_path
        
        if not copy_with_retries(src, dst):
            failed_copies.append((rel_video_path, "Failed to copy after 3 attempts"))

    if failed_copies:
        print(f"Failed to copy {len(failed_copies)} videos")
    
    return failed_copies

# Function to copy results back to scratch storage after processing

def copy_results_to_scratch(local_output: Path, scratch_output: Path):

    """
    Copy processed images from local SSD back to Lustre shared storage 
    """

    print("Uploading: Copying results back to scratch storage...")
    
    try:
        # Ensure the destination exists
        scratch_output.mkdir(parents=True, exist_ok=True)
        # Add a trailing slash to the source to copy contents
        source_path = str(local_output) + "/"
        subprocess.run(["rsync", "-a", source_path, str(scratch_output)], check=True)

    except (FileNotFoundError, subprocess.CalledProcessError):
        print("rsync not found or failed, falling back to Python's shutil...")
        if local_output.exists():
            shutil.copytree(local_output, scratch_output, dirs_exist_ok=True)


def cleanup_local_storage():
    """
    Clean up local SSD to free space
    """
    if LOCAL_WORK_DIR.exists():
        print("Cleaning up local storage...")
        shutil.rmtree(LOCAL_WORK_DIR)
    

def get_available_cores():
    """
    Get number of cores to use (all available cores on this node)
    """
    return int(os.environ.get('SLURM_CPUS_PER_TASK', cpu_count()))
    


# =========================================
# --- Local Video Processing Functions ---
# =========================================

def process_video_local(rel_video_path: Path, frame_extraction_mode, scratch_output: Path) -> tuple:
    """

    Process a single video file on local SSD: extract a frame determined by 'frame_extraction_mode' , downsample, save as JPG
    with a unique filename (YYYYMMDD_HH_MM.jpg), and mark it as done.

    This is the function that will be run in parallel by the worker processes in the Pool.

    Returns:
        A tuple (status_string, data) for safe logging

    """

    local_input = LOCAL_WORK_DIR / "input"
    local_output = LOCAL_WORK_DIR / "output"

    input_path = local_input / rel_video_path
    
    # Check if already processed (local .done file)
    try: 
        base_name = get_unique_basename(rel_video_path)
        date, hour, minute_str = base_name.split("_")
    except Exception:
        return ('error_parse_path', str(rel_video_path))

    
    unique_filename = f"{base_name}.jpg"
    
    output_image_path = local_output / date / hour / unique_filename
    final_output_path = scratch_output / date / hour / unique_filename

    if final_output_path.exists():
        return ('already_done', None)

    output_image_path.parent.mkdir(parents=True, exist_ok=True)
        
    cap = cv2.VideoCapture(str(input_path))

    if not cap.isOpened():
        return ('error_open_video', str(rel_video_path))
    
    try:
        total_frames = cap.get(cv2.CAP_PROP_FRAME_COUNT)
        if not np.isfinite(total_frames) or not is_valid_video(int(total_frames)):
            return ('error_invalid_video', str(rel_video_path))
        total_frames = int(total_frames)
        

        # Frame extraction logic
        if frame_extraction_mode == "random":
            frame_index_to_extract = random.randint(0, min(total_frames - 1, MAX_FRAME_INDEX))
        else:
            frame_index_to_extract = int(frame_extraction_mode)
            if frame_index_to_extract < 0 or frame_index_to_extract >= total_frames:
                return ('error_frame_index_out_of_bounds', str(rel_video_path))

        cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index_to_extract)  # Set to last frame
        ret, frame = cap.read()

        if not ret or not is_valid_frame(frame):
            return ('error_read_frame', str(rel_video_path))
        
        # Quality of frame checks 

        if is_greyscale(frame):
            return ('greyscale', {'base_name': base_name, 'date': date, 'hour': hour, 'minute': minute_str.zfill(2)})
        
        original_shape = frame.shape[:2]

        if original_shape != FRAME_SIZE:
            resized_frame = cv2.resize(frame, FRAME_SIZE, interpolation=cv2.INTER_LANCZOS4)
            status_to_return = 'success_resized'
            data_to_return = {'base_name': base_name, 'original_shape': f"{original_shape[0]}x{original_shape[1]}"}
        else:
            resized_frame = frame.copy()
            status_to_return = 'success'
            data_to_return = None


        if not is_correct_size(resized_frame, FRAME_SIZE):
            return ('error_resize', str(rel_video_path))

        # Save the final image as JPEG
        cv2.imwrite(str(output_image_path), resized_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
        return (status_to_return, data_to_return)

    except Exception as e:
        return ('error_exception', f"{rel_video_path}: {str(e)}")
    finally:
        cap.release()



# =========================================
# --- MAIN ORCHESTRATION LOGIC ---
# =========================================

# Generation of list of videos to process 

def generate_video_list_and_file(all_videos_file: Path):
    """
    Creates a master list of all video paths in the scratch input directory.
    This should be run once to generate the list, or checked at the start of the master script.
    """
    
    if all_videos_file.exists():
        print(f"Found existing video list: {all_videos_file}")
        return

    print("Generating master video list... This may take a while.")
    all_videos_file.parent.mkdir(parents=True, exist_ok=True)

    glob_pattern = "????????/??/*.mp4"
    print(f"Searching for files in {SCRATCH_INPUT} matching pattern: '{glob_pattern}'")

    # Use rglob to search recursively. The paths will be absolute.
    all_absolute_paths = SCRATCH_INPUT.glob(glob_pattern)
    
    # We need to convert them to relative paths for consistency
    video_paths_relative = [p.relative_to(SCRATCH_INPUT) for p in all_absolute_paths]
    
    # --- Writing the sorted list to the file ---
    if not video_paths_relative:
        print("Warning: No video files were found matching the expected directory structure.")
        # Create an empty file to prevent re-running this on every job
        all_videos_file.touch()
        return

    print(f"Found {len(video_paths_relative)} video files. Sorting and writing to master list...")
    with open(all_videos_file, 'w') as f:
        # Sort the paths to ensure deterministic chunking
        for path in sorted(video_paths_relative):
            f.write(f"{path}\n")
            
    print(f"Master video list successfully saved to {all_videos_file}")

# Main Processing Function on a single node 

def process_chunk_on_node(chunk_id: int, 
                          total_chunks: int, 
                          all_videos_file: Path, 
                          frame_extraction_mode, 
                          scratch_output: Path,
                          limit: int = None):

    """Main processing function for a single node."""
    node_name = os.environ.get('SLURMD_NODENAME', 'local-machine')
    print(f"--- Node {node_name} processing chunk {chunk_id+1}/{total_chunks} ---")

    local_input, local_output = setup_local_workspace() # setup local workspace
    
    try:
        video_chunk = get_video_chunk(chunk_id, total_chunks, all_videos_file)
        if not video_chunk:
            print("No videos in this chunk. Exiting.")
            return
        
        if limit is not None and limit > 0:
            print(f"--- !!! TEST MODE: Limiting processing to the first {limit} videos in this chunk. !!! ---")
            video_chunk = video_chunk[:limit]
        # ===================================================================
        
        print(f"This node will process {len(video_chunk)} videos.")
        # STAGE 1: Copy data from Scratch to local SSD
        copy_start = time.perf_counter()
        failed_copies = copy_videos_to_local(video_chunk, local_input, SCRATCH_INPUT)
        videos_to_process = [v for v in video_chunk if v not in [fc[0] for fc in failed_copies]]
        print(f"Data staging (Loading from {SCRATCH_INPUT} to local SSD) took {time.perf_counter() - copy_start:.2f}s")

        # STAGE 2: Process videos locally using all available cores
        process_start = time.perf_counter()
        num_cores = get_available_cores()
        print(f"Processing {len(videos_to_process)} videos with {num_cores} cores...")

        process_func = partial(
            process_video_local, 
            frame_extraction_mode=frame_extraction_mode, 
            scratch_output=scratch_output)
        
        with Pool(processes=num_cores) as pool:
            results = list(tqdm(
                pool.imap_unordered(process_func, videos_to_process),
                total=len(videos_to_process),
                desc="Processing on local SSD"
            ))
        print(f"Local processing took {time.perf_counter() - process_start:.2f}s")
    
        # STAGE 3: Process results and write logs
        greyscale_records = []
        bigdash = "=" * 100
        dash = "-" * 40
        error_logs = [f"\n {bigdash} \n {dash} Error log for chunk {chunk_id} {dash}\n {bigdash} \n"]

        for path, reason in failed_copies:
            error_logs.append(f"COPY_TO_LOCAL_FAILED: {path} - {reason}")
    
        # Unpack results from the pool
        summary = Counter(r[0] for r in results)
        for status, data in results:
            if status == 'greyscale':
                greyscale_records.append(data)
            elif status not in ['success', 'skipped']:
                error_logs.append(f"{status.upper()}: {data}")

        # Each chunk gets its own unique temporary output directory on scratch
        chunk_output_dir = scratch_output / f"tmp_chunk_{chunk_id:03d}"
        chunk_output_dir.mkdir(parents=True, exist_ok=True)

        # Write logs to the final (local) output directory, named by chunk

        if greyscale_records:
            greyscale_csv_path = chunk_output_dir / "greyscale_records.csv"
            with open(greyscale_csv_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=['base_name', 'date', 'hour', 'minute'])
                writer.writeheader()
                writer.writerows(greyscale_records)

        # Write error logs if any errors occurred
        if len(error_logs) > 1:
            error_log_path = chunk_output_dir / "error_log.txt"
            with open(error_log_path, 'w') as f:
                f.write("\n".join(error_logs))

        # STAGE 4: Copy results (images) from local SSD back to Scratch
        upload_start = time.perf_counter()
        copy_results_to_scratch(local_output, chunk_output_dir / "images")
        print(f"Result upload took {time.perf_counter() - upload_start:.2f}s")

        # Final summary for this node
        print("\n--- Chunk Summary ---")
        for status, count in summary.items():
            print(f"  {status.capitalize()}: {count}")
        print("---------------------")

    finally:
        # STAGE 5: Always clean up local storage
        cleanup_local_storage()

def main():

    """Main entry point: parses arguments and starts processing."""
    
    parser = argparse.ArgumentParser(
        description="HPC video chunk processor with local staging.",
        formatter_class=argparse.RawTextHelpFormatter
        )

    # --- Mode of Operation ---
    parser.add_argument(
        "--generate-list", 
        action="store_true", 
        help="Run in list generation mode. Scans for all videos and creates a master list.\n"
             "When this flag is used, --chunk-id and --total-chunks are ignored."
    )

    # --- Processing Mode Arguments ---
    # Make them NOT required at the parser level
    parser.add_argument(
        "--chunk-id", 
        type=int, 
        help="The ID of the chunk this job should process (0-based). Required for processing mode."
    )
    parser.add_argument(
        "--total-chunks", 
        type=int, 
        help="The total number of chunks the dataset is split into. Required for processing mode."
    )

    parser.add_argument(
        "--limit", 
        type=int,
        default=None,  # Default is None, meaning no limit unless specified
        help="Limit the number of files processed in a chunk to N (for testing purposes)."
    )

    parser.add_argument(
        "--frame_extraction_mode",
        type=str,
        default="random",
        help="Frame extraction mode: 'random' or a specific frame index (e.g., '0')."
    )


    args = parser.parse_args()
    
    # Define where the master list of all video files is stored
    all_videos_file = SCRATCH_INPUT / "all_video_paths.txt"
    
    if args.generate_list:
        print("Mode: Generating master video list...")
        generate_video_list_and_file(all_videos_file)
        print("List generation complete.")
    else:
        
        if args.chunk_id is None or args.total_chunks is None:
            parser.error("In processing mode, --chunk-id and --total-chunks are required.")
        
        if not all_videos_file.exists():
            print("Error: Master video list not found. Please run with --generate-list first.")
            return
    

        scratch_output_path = None
        if args.frame_extraction_mode == "random":
            scratch_output_path = VSC_SCRATCH_PATH / "output_frames_random"
        else:
            try: 
                frame_index = int(args.frame_extraction_mode)
                scratch_output_path = VSC_SCRATCH_PATH / f"output_frames_{frame_index}" #This frame will be set to zero index for the first frame
            except ValueError:
                parser.error("--frame-extraction-mode must be 'random' or an integer frame index.")
            
        print(f"Mode: Processing chunk {args.chunk_id}/{args.total_chunks}.")
        print(f"Frame Extraction Mode: {args.frame_extraction_mode}")
        print(f"Output will be saved to: {scratch_output_path}")


        process_chunk_on_node(
            args.chunk_id, 
            args.total_chunks, 
            all_videos_file, 
            args.frame_extraction_mode,
            scratch_output=scratch_output_path,
            limit=args.limit
            )

if __name__ == "__main__":
    main()
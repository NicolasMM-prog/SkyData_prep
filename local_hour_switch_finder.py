import os
from datetime import datetime

def find_dst_transition_dates(root_folder: str):
    """
    Analyzes a directory structure of D:\\path\\YYYYMMDD\\HH to find dates where the
    first hour of the day transitions specifically between 05:00 and 07:00.

    Args:
        root_folder: The root directory containing the YYYYMMDD folders.

    Returns:
        A dictionary of transition dates and the specific change in start hour.
    """
    daily_start_hours = {}

    # --- Step 1 & 2: Scan folders and find the earliest hour for each day ---
    print(f"Scanning directory: {root_folder}...")
    
    # Check if the root folder exists
    if not os.path.isdir(root_folder):
        print(f"Error: The directory '{root_folder}' does not exist.")
        return {}

    for date_folder in os.listdir(root_folder):
        date_path = os.path.join(root_folder, date_folder)
        
        # Ensure it is a directory and has the correct date format 'YYYYMMDD'
        if os.path.isdir(date_path) and len(date_folder) == 8 and date_folder.isdigit():
            min_hour = 99  # Initialize with a high number
            found_hour_folder = False
            for hour_folder in os.listdir(date_path):
                hour_path = os.path.join(date_path, hour_folder)
                # Check if it's a directory, has a 2-digit name, and is a number
                if os.path.isdir(hour_path) and len(hour_folder) == 2 and hour_folder.isdigit():
                    found_hour_folder = True
                    min_hour = min(min_hour, int(hour_folder))
            
            if found_hour_folder:
                daily_start_hours[date_folder] = f"{min_hour:02d}"

    if not daily_start_hours:
        print("No valid date or hour folders found. Please check the directory path and folder structure.")
        return {}

    # --- Step 3: Sort dates and detect specific 05 <--> 07 transitions ---
    sorted_dates = sorted(daily_start_hours.keys())
    
    transition_dates = {}
    previous_hour = None

    for date_str in sorted_dates:
        current_hour = daily_start_hours[date_str]
        
        # --- MODIFIED SECTION ---
        # Only capture the transition if it is specifically between 05 and 07
        if previous_hour is not None:
            is_summer_to_winter = (previous_hour == '05' and current_hour == '07')
            is_winter_to_summer = (previous_hour == '07' and current_hour == '05')

            if is_summer_to_winter or is_winter_to_summer:
                transition_dates[date_str] = f"Start hour changed from {previous_hour} to {current_hour}"
        
        previous_hour = current_hour

    return transition_dates

# --- Main part of the script ---
if __name__ == "__main__":
    # !!! IMPORTANT !!!
    # SET THIS VARIABLE to your main video folder path
    # Use a raw string (r"...") or double backslashes (\\) for Windows paths.
    root_folder = r"D:\Vliet12Mpix" 

    transitions = find_dst_transition_dates(root_folder)

    # --- Step 4: Report the findings ---
    if transitions:
        print("\n--- DST Transition Dates Found (05:00 <--> 07:00) ---")
        for date, change in transitions.items():
            dt_obj = datetime.strptime(date, "%Y%m%d")
            # Format to a more readable date and show the day of the week
            print(f"On {dt_obj.strftime('%Y-%m-%d')} ({dt_obj.strftime('%A')}): {change}")
        print("\nThese dates likely correspond to the start and end of Daylight Saving Time.")
    else:
        print("\nNo transitions between 05:00 and 07:00 start hours were detected.")
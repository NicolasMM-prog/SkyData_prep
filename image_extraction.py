import os 
import cv2
import random
from datetime import datetime, timedelta

def get_date_from_folder(folder_name):

    """
    Try to parse a day-folder names as a date in YYYYMMDD format

    Returns a datetime object if succesful, None if not
    """

    try:
        return datetime.strptime(folder_name, "%Y%m%d")
    except ValueError:
        return None
    


def list_date_folders(main_folder):
    """
    List all subfolders of Vliet12Mpix folder

    Returns a sorted list of tuples: (date,full_path)

    """

    date_folders = []

    for entry in os.listdir(main_folder):
        full_path = os.path.join(main_folder,entry)
        if os.path.isdir(full_path):
            date = get_date_from_folder(entry)
            if date: 
                date_folders.append((date,full_path))
    date_folders.sort(key = lambda x: x[0])

    return date_folders


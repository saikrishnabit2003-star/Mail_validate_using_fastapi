
import json
from pathlib import Path

from datetime import datetime, date
import math

import numpy as np
import pandas as pd

BASE_DIR = Path(__file__).resolve().parents[2]

# STORAGE_DIR = BASE_DIR / "storage"

# JOBS_FILE = STORAGE_DIR / "bulk_jobs.json"

from pathlib import Path

STORAGE_DIR = Path("storage")
RESULTS_DIR = STORAGE_DIR / "bulk_results"
JOBS_FILE = STORAGE_DIR / "bulk_jobs.json"

JOBS_FILE.parent.mkdir(parents=True, exist_ok=True)
STORAGE_DIR.mkdir(parents=True, exist_ok=True)
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def load_jobs() -> dict:
    if not JOBS_FILE.exists():
        return {}

    try:
        with open(JOBS_FILE, "r", encoding="utf-8") as file:
            return json.load(file)

    except json.JSONDecodeError:
        return {}


def save_jobs(jobs: dict) -> None:
    temp_file = JOBS_FILE.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(jobs, file, indent=4 ,default=str)

    temp_file.replace(JOBS_FILE)


def save_job_results(job_id: str, results: list) -> None:
    result_file = RESULTS_DIR / f"{job_id}.json"

    temp_file = result_file.with_suffix(".tmp")

    with open(temp_file, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4 , default=str)

    temp_file.replace(result_file)


def load_job_results(job_id: str) -> list:
    result_file = RESULTS_DIR / f"{job_id}.json"

    if not result_file.exists():
        return []

    try:
        with open(result_file, "r", encoding="utf-8") as file:
            return json.load(file)

    except json.JSONDecodeError:
        return []

def json_serializer(value):
    if isinstance(value, (pd.Timestamp, datetime, date)):
        return value.isoformat()

    if isinstance(value, np.integer):
        return int(value)

    if isinstance(value, np.floating):
        value = float(value)

    if isinstance(value, np.bool_):
        return bool(value)

    if pd.isna(value):
        return None

    if isinstance(value, float) and not math.isfinite(value):
        return None

    raise TypeError(
        f"Type {type(value).__name__} is not JSON serializable"
    )
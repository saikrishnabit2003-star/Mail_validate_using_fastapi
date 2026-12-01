
import json
import threading
from pathlib import Path


class JSONStorageService:

    def __init__(self):
        # Project root directory
        self.base_dir = Path(__file__).resolve().parents[2]

        self.storage_dir = self.base_dir / "storage"
        self.results_dir = self.storage_dir / "bulk_results"

        self.jobs_file = self.storage_dir / "bulk_jobs.json"

        # Create folders if they do not exist
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)

        # Prevent simultaneous file writes within this process
        self.lock = threading.RLock()

        # Load existing jobs when the service starts
        self.jobs = self.load_jobs()

    # --------------------------------
    # Load job metadata
    # --------------------------------
    def load_jobs(self):
        if not self.jobs_file.exists():
            return {}

        with open(self.jobs_file, "r", encoding="utf-8") as file:
            return json.load(file)

    # --------------------------------
    # Save job metadata
    # --------------------------------
    def save_jobs(self):
        with self.lock:
            temp_file = self.jobs_file.with_suffix(".tmp")

            with open(temp_file, "w", encoding="utf-8") as file:
                json.dump(self.jobs, file, indent=4)

            temp_file.replace(self.jobs_file)

    # --------------------------------
    # Create a new job
    # --------------------------------
    def create_job(self, job_id, total_emails):

        with self.lock:
            self.jobs[job_id] = {
                "job_id": job_id,
                "status": "pending",
                "total_emails": total_emails,
                "processed_emails": 0,
                "valid_emails": 0,
                "invalid_emails": 0,
                "failed_emails": 0
            }

            self.save_jobs()

    # --------------------------------
    # Update job status and progress
    # --------------------------------
    def update_job(self, job_id, **updates):

        with self.lock:
            if job_id not in self.jobs:
                raise ValueError(f"Job not found: {job_id}")

            self.jobs[job_id].update(updates)

            self.save_jobs()

    # --------------------------------
    # Save validation results
    # --------------------------------
    def save_results(self, job_id, results):

        result_file = self.results_dir / f"{job_id}.json"

        with self.lock:
            temp_file = result_file.with_suffix(".tmp")

            with open(temp_file, "w", encoding="utf-8") as file:
                json.dump(results, file, indent=4)

            temp_file.replace(result_file)

    # --------------------------------
    # Load validation results
    # --------------------------------
    def load_results(self, job_id):

        result_file = self.results_dir / f"{job_id}.json"

        if not result_file.exists():
            return []

        with open(result_file, "r", encoding="utf-8") as file:
            return json.load(file)

    # --------------------------------
    # Get one job
    # --------------------------------
    def get_job(self, job_id):

        with self.lock:
            return self.jobs.get(job_id)

    # --------------------------------
    # Get all jobs
    # --------------------------------
    def get_all_jobs(self):

        with self.lock:
            return self.jobs.copy()


# Shared storage service instance
json_storage = JSONStorageService()


import threading
import uuid
from datetime import datetime, timezone

from app.services.json_storage import (
    load_jobs,
    save_jobs,
    save_job_results,
    load_job_results,
)


class JobManager:

    def __init__(self):
        self.jobs = {}
        self.lock = threading.Lock()

        # Restore previously saved jobs
        self.load_saved_jobs()

    def create_job(self):
        """
        Create a new bulk validation job.
        """

        job_id = str(uuid.uuid4())

        job_data = {
            "job_id": job_id,
            "status": "pending",
            "total_rows": 0,
            "processed_rows": 0,
            "valid_count": 0,
            "invalid_count": 0,
            "progress": 0,
            "error": None,
            "results": [],
            "created_at": self.get_timestamp(),
            "updated_at": self.get_timestamp(),
        }

        with self.lock:
            self.jobs[job_id] = job_data

        self.persist_job(job_id)

        return job_id

    
    def update_job(self, job_id: str, **updates):
        """
        Update job information and save it to JSON.
        Supports keyword arguments from run_bulk_job().
        """

        with self.lock:
            job = self.jobs.get(job_id)

            if not job:
                return False

            job.update(updates)
            
            job["updated_at"] = self.get_timestamp()

        self.persist_job(job_id)

        return True


    def get_job(self, job_id: str):
        """
        Get job information.
        """

        with self.lock:
            job = self.jobs.get(job_id)

            if not job:
                return None

            return job.copy()

    def persist_job(self, job_id: str):
        """
        Save job metadata and results to JSON files.
        """

        with self.lock:
            job = self.jobs.get(job_id)

            if not job:
                return

            job_metadata = {
                key: value
                for key, value in job.items()
                if key != "results"
            }

            results = job.get("results", [])

        jobs_data = load_jobs()
        jobs_data[job_id] = job_metadata

        save_jobs(jobs_data)

        save_job_results(job_id, results)

    def load_saved_jobs(self):
        """
        Restore saved jobs and results from JSON.
        """

        saved_jobs = load_jobs()

        with self.lock:
            for job_id, job_data in saved_jobs.items():

                results = load_job_results(job_id)

                job_data["results"] = results

                self.jobs[job_id] = job_data

    @staticmethod
    def get_timestamp():
        """
        Return current UTC timestamp.
        """
        # print("before rs")
        rs=datetime.now(timezone.utc).isoformat()
        # print("after rs")
        return str(rs)


# Create one shared JobManager instance
job_manager = JobManager()

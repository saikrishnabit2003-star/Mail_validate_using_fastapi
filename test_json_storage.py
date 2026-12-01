
from app.services.json_storage import (
    save_jobs,
    load_jobs,
    save_job_results,
    load_job_results,
)


# Sample job
jobs = {
    "job_001": {
        "status": "completed",
        "total": 100,
        "processed": 100,
        "valid": 80,
        "invalid": 20,
    }
}

# Save job information
save_jobs(jobs)

# Load job information
loaded_jobs = load_jobs()

print("Jobs:", loaded_jobs)


# Sample validation results
results = [
    {
        "email": "test@example.com",
        "status": "valid",
    },
    {
        "email": "invalid-email",
        "status": "invalid",
    },
]

# Save results
save_job_results("job_001", results)

# Load results
loaded_results = load_job_results("job_001")

print("Results:", loaded_results)

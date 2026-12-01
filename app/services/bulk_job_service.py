
from io import BytesIO

import pandas as pd

from app.services.job_manager import job_manager
from app.services.bulk_validation_service import (
    BulkValidationService,
)


def run_bulk_job(
    job_id,
    file_content,
    filename,
    email_column,
    sheet_name=None,
):
    job_manager.update_job(
        job_id,
        status="running",
    )

    try:
        file_buffer = BytesIO(file_content)

        if filename.lower().endswith(".csv"):
            df = pd.read_csv(file_buffer)

        elif filename.lower().endswith((".xlsx", ".xls")):
            df = pd.read_excel(
                file_buffer,
                sheet_name=sheet_name or 0,
            )

        else:
            raise ValueError("Unsupported file format")

        df = df.reset_index(drop=True)

        job_manager.update_job(
            job_id,
            total_rows=len(df),
        )

        service = BulkValidationService()

        def update_progress(processed, total):
            progress = (
                round((processed / total) * 100)
                if total else 100
            )

            job_manager.update_job(
                job_id,
                processed_rows=processed,
                progress=progress,
            )

        result = service.validate_dataframe(
            df,
            email_column,
            progress_callback=update_progress,
        )

        job_manager.update_job(
            job_id,
            status="completed",
            processed_rows=result["processed_rows"],
            total_rows=result["total_rows"],
            progress=100,
            results=result["data"].to_dict(orient="records"),
            processing_time=result["processing_time"],
        )

    except Exception as exc:
        job_manager.update_job(
            job_id,
            status="failed",
            error=str(exc),
        )

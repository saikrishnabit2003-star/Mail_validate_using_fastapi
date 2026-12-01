
from fastapi import APIRouter

from .schemas import Emailvalitationrequest
from app.services.validation_service import ValidationService

from fastapi import UploadFile, File, Form, HTTPException
from io import BytesIO
import pandas as pd

from app.services.bulk_validation_service import (
    BulkValidationService
)
from app.api.schemas import RetryRequest
from fastapi.responses import StreamingResponse
from app.api.schemas import ExportRequest
from app.services.export_service import ExportService

from fastapi import BackgroundTasks
from app.services.job_manager import job_manager
from app.services.bulk_job_service import run_bulk_job

router = APIRouter(
    prefix="/api",
    tags=["Email Validation"]
)

validation_service = ValidationService()

export_service = ExportService()

@router.post("/validate")
def validate_email(request: Emailvalitationrequest):

    result = validation_service.validate_email(
        str(request.email)
    )

    return result

bulk_service = BulkValidationService()


@router.post("/validate/bulk")
async def validate_bulk(
    file: UploadFile = File(...),
    email_column: str = Form(...),
    sheet_name: str = Form(None),
):

    try:
        content = await file.read()

        if file.filename.lower().endswith(".csv"):
            df = pd.read_csv(BytesIO(content))

        elif file.filename.lower().endswith(
            (".xlsx", ".xls")
        ):
            if sheet_name:
                df = pd.read_excel(
                    BytesIO(content),
                    sheet_name=sheet_name
                )
            else:
                df = pd.read_excel(BytesIO(content))

        else:
            raise HTTPException(
                status_code=400,
                detail="Unsupported file format"
            )

        result = bulk_service.validate_dataframe(
            df,
            email_column
        )

        return {
            "filename": file.filename,
            "total_rows": result["total_rows"],
            "processed_rows": result["processed_rows"],
            "processing_time": result["processing_time"],
            "results": result["data"].to_dict(
                orient="records"
            ),
        }

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc)
        )

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Bulk validation failed: {str(exc)}"
        )

@router.get("/network-health")
def network_health():

    results = validation_service.check_network_health()

    return {
        "status": "completed",
        "smtp_ports": results
    }

RETRYABLE_STATUSES = {
    "DnsError",
    "smtpError",
    "smtpConnectionTimeout",
}

@router.post("/validate/retry")
def retry_validation(request: RetryRequest):

    retry_results = []
    skipped_results = []

    for item in request.emails:

        if item.status not in RETRYABLE_STATUSES:
            skipped_results.append({
                "email": str(item.email),
                "reason": "Status is not retryable",
                "status": item.status,
            })
            continue

        result = validation_service.validate_email(
            str(item.email)
        )

        retry_results.append(result)

    return {
        "total_requested": len(request.emails),
        "total_retried": len(retry_results),
        "total_skipped": len(skipped_results),
        "retry_results": retry_results,
        "skipped_results": skipped_results,
    }



@router.post("/export")
def export_results(request: ExportRequest):

    df = pd.DataFrame(request.results)

    if df.empty:
        raise HTTPException(
            status_code=400,
            detail="No validation results to export"
        )

    if request.email_column not in df.columns:
        raise HTTPException(
            status_code=400,
            detail="Email column not found in results"
        )

    if request.export_type == "csv":

        output = export_service.create_csv(df)

        return StreamingResponse(
            output,
            media_type="text/csv",
            headers={
                "Content-Disposition":
                    'attachment; filename="validated_emails.csv"'
            },
        )

    output = export_service.create_excel(
        df,
        request.email_column,
        export_mode=request.export_mode,
        selected_columns=request.selected_columns,
    )

    filename = (
        "clean_validated_emails.xlsx"
        if request.export_mode == "clean"
        else "validated_emails.xlsx"
    )

    return StreamingResponse(
        output,
        media_type=(
            "application/vnd.openxmlformats-officedocument."
            "spreadsheetml.sheet"
        ),
        headers={
            "Content-Disposition":
                f'attachment; filename="{filename}"'
        },
    )


@router.post("/validate/bulk/jobs")
async def start_bulk_job(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    email_column: str = Form(...),
    sheet_name: str = Form(None),
):
    content = await file.read()

    job_id = job_manager.create_job()
    
    background_tasks.add_task(
        run_bulk_job,
        job_id,
        content,
        file.filename,
        email_column,
        sheet_name,
    )

    return {
        "job_id": job_id,
        "status": "queued",
        "message": "Bulk validation job started",
    }

@router.get("/validate/bulk/jobs/{job_id}")
def get_bulk_job_status(job_id: str):

    job = job_manager.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    job.pop("results", None)

    return job

@router.get("/validate/bulk/jobs/{job_id}/results")
def get_bulk_job_results(job_id: str):

    job = job_manager.get_job(job_id)

    if job is None:
        raise HTTPException(
            status_code=404,
            detail="Job not found",
        )

    if job["status"] != "completed":
        raise HTTPException(
            status_code=409,
            detail="Job is not completed yet",
        )

    return {
        "job_id": job_id,
        "total_rows": job["total_rows"],
        "results": job["results"],
    }
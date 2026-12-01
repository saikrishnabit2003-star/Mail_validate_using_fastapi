
import re
import time
import concurrent.futures
from typing import Callable, Optional
# from app.services.json_storage_service import json_storage
import pandas as pd

from app.core.validator_core import EmailValidator


class BulkValidationService:

    def __init__(self):
        self.validator = EmailValidator()

    def process_row(self, row_index: int, emails: list[str]) -> dict:
        try:
            classifications = []
            statuses = []
            domains = []
            providers = []

            for email in emails:
                result = self.validator.validate(email)

                classification = result.get("classification", "Unknown")
                status = result.get("status", "Unknown")
                domain = result.get("domain", "").lower()
                provider = result.get("provider", "Other")

                # Preserve the original Outlook protection behavior
                if status == "providerProtected" and provider == "outlook":
                    classification = "Risky"

                classifications.append(classification)
                statuses.append(status)
                domains.append(domain)
                providers.append(provider)

            return {
                "row_index": row_index,
                "classification": ",".join(classifications),
                "status": ",".join(statuses),
                "domain": ",".join(domains),
                "provider": ",".join(providers),
            }

        except Exception as exc:
            return {
                "row_index": row_index,
                "classification": "Error",
                "status": f"RowError: {str(exc)}",
                "domain": "",
                "provider": "",
            }

    def validate_dataframe(
        self,
        df: pd.DataFrame,
        email_column: str,
        progress_callback: Optional[Callable[[int, int], None]] = None,
    ) -> dict:

        # Reset index so result positions match DataFrame positions
        df = df.reset_index(drop=True).copy()

        if email_column not in df.columns:
            raise ValueError(
                f"Email column '{email_column}' not found"
            )

        total_rows = len(df)

        # Handle an empty DataFrame
        if total_rows == 0:
            df["classification"] = []
            df["status code"] = []
            df["domain"] = []
            df["domainprovider"] = []

            return {
                "data": df,
                "total_rows": 0,
                "processed_rows": 0,
                "processing_time": 0,
            }

        results = [None] * total_rows
        email_tasks = []

        # Prepare email tasks
        for index, value in df[email_column].items():

            if pd.isna(value):
                emails = []
            else:
                emails = [
                    email.strip()
                    for email in re.split(r"[,;]", str(value))
                    if email.strip()
                ]

            email_tasks.append((index, emails))

        chunk_size = 500
        max_workers = 15

        processed_count = 0
        start_time = time.time()

        # Reuse the same thread pool for all chunks
        with concurrent.futures.ThreadPoolExecutor(
            max_workers=max_workers
        ) as executor:

            for start in range(0, total_rows, chunk_size):

                chunk = email_tasks[start:start + chunk_size]

                futures = [
                    executor.submit(
                        self.process_row,
                        index,
                        emails,
                    )
                    for index, emails in chunk
                ]

                for future in concurrent.futures.as_completed(futures):

                    result = future.result()

                    row_index = result["row_index"]
                    results[row_index] = result

                    processed_count += 1

                    # Update progress
                    if progress_callback:
                        progress_callback(
                            processed_count,
                            total_rows,
                        )

        # Add validation results to DataFrame
        df["classification"] = [
            result["classification"] for result in results
        ]

        df["status code"] = [
            result["status"] for result in results
        ]

        df["domain"] = [
            result["domain"] for result in results
        ]

        df["domainprovider"] = [
            result["provider"] for result in results
        ]

        processing_time = round(time.time() - start_time, 2)

        return {
            "total_rows": total_rows,
            "data": df,
            "processed_rows": processed_count,
            "processing_time": processing_time,
        }

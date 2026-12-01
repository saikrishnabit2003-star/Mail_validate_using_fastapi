from pydantic import BaseModel,EmailStr
from typing import Literal

class Emailvalitationrequest(BaseModel):
    email:EmailStr

class RetryEmailItem(BaseModel):
    email: EmailStr
    status: str


class RetryRequest(BaseModel):
    emails: list[RetryEmailItem]

class ExportRequest(BaseModel):
    results: list[dict]
    email_column: str
    export_type: Literal["excel", "csv"] = "excel"
    export_mode: Literal["all", "clean"] = "all"
    selected_columns: list[str] | None = None
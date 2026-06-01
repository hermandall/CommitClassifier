import datetime
from enum import Enum
from typing import Optional

from sqlmodel import Field, SQLModel


class AnalysisStatus(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"


class AnalysisJob(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    repository_id: int = Field(foreign_key="repository.id", index=True)
    status: AnalysisStatus = Field(default=AnalysisStatus.QUEUED, index=True)
    error_message: Optional[str] = None
    created_at: datetime.datetime = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC))
    started_at: Optional[datetime.datetime] = None
    finished_at: Optional[datetime.datetime] = None

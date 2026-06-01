import datetime
from typing import Optional

from sqlmodel import Field, SQLModel


class Repository(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    url: str
    normalized_url: str = Field(index=True, unique=True)
    local_path: str
    created_at: datetime.datetime = Field(default_factory=lambda: datetime.datetime.now(datetime.UTC))

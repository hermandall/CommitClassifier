from typing import Optional, List, Dict
from sqlmodel import SQLModel, Field, JSON, Column
import datetime

class Commit(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    repository_id: int = Field(foreign_key="repository.id", index=True)
    hash: str = Field(index=True)
    author: str
    date: datetime.datetime
    message: str
    files: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    
    primary_category: Optional[str] = None
    secondary_tags: List[str] = Field(default_factory=list, sa_column=Column(JSON))
    
    heuristic_labeled: bool = False
    model_id: Optional[str] = None
    prompt_mode: Optional[str] = None
    
    diffs: Dict[str, str] = Field(default_factory=dict, sa_column=Column(JSON))

from typing import Optional, List, Dict
from sqlmodel import SQLModel, Field, JSON, Column
import datetime

class Commit(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    hash: str = Field(index=True, unique=True)
    author: str
    date: datetime.datetime
    message: str
    files: List[str] = Field(default=[], sa_column=Column(JSON))
    
    primary_category: Optional[str] = None
    secondary_tags: List[str] = Field(default=[], sa_column=Column(JSON))
    
    heuristic_labeled: bool = False
    model_id: Optional[str] = None
    prompt_mode: Optional[str] = None
    
    diffs: Dict[str, str] = Field(default={}, sa_column=Column(JSON))

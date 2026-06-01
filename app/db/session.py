from sqlmodel import SQLModel, create_engine, Session
from app.core.config import settings

# Import table models so SQLModel.metadata contains every table before create_all().
from app.models.repository import Repository  # noqa: F401
from app.models.analysis_job import AnalysisJob  # noqa: F401
from app.models.commit import Commit  # noqa: F401

engine = create_engine(settings.DATABASE_URL, echo=True)

def init_db():
    SQLModel.metadata.create_all(engine)

def get_session():
    with Session(engine) as session:
        yield session

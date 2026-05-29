from sqlalchemy import create_engine, Column, String, Text, DateTime
from sqlalchemy.orm import declarative_base, Session
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime, timezone
from dotenv import load_dotenv
import os
import uuid

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
engine = create_engine(DATABASE_URL, echo=False)
Base = declarative_base()


class Job(Base):
    """Represents a background processing job."""
    __tablename__ = "jobs"

    id = Column(String, primary_key=True)  # job_abc123
    # pending, running, completed, failed
    status = Column(String, default="pending")
    task = Column(String, nullable=False)      # summarise, extract, evaluate
    input = Column(JSONB)                       # input data as JSON
    result = Column(JSONB)                       # output data as JSON
    error = Column(Text)                        # error message if failed
    webhook_url = Column(String)                      # optional callback URL
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    completed_at = Column(DateTime, nullable=True)

    def __repr__(self):
        return f"<Job id={self.id} status={self.status} task={self.task}>"


def generate_job_id() -> str:
    """Generate a unique job ID like job_a3f8b2c1."""
    return f"job_{uuid.uuid4().hex[:8]}"


if __name__ == "__main__":
    print("Creating jobs table...")
    Base.metadata.create_all(engine)
    print("Done.")

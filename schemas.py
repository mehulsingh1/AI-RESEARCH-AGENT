from pydantic import BaseModel
from typing import Optional, List

class ResearchRequest(BaseModel):
    topic: str

class TaskStatus(BaseModel):
    task_id: str
    topic: str
    status: str  # "created", "running", "completed", "failed"
    content: Optional[str] = None
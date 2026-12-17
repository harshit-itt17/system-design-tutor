from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.constants.tutoring import TeachingStyle


class UpdateLearnerRequest(BaseModel):
    teaching_style: TeachingStyle


class LearnerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    username: str | None
    role: str
    teaching_style: str
    created_at: datetime

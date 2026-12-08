from typing import Optional
from pydantic import BaseModel, Field


class HRPipelineState(BaseModel):

    # Database IDs
    candidate_id: Optional[int] = None
    job_position_id: Optional[int] = None

    # Candidate and Job Information
    candidate_resume: str = ""
    job_title: str = ""
    job_description: str = ""
    required_skills: str = ""

    # AI Results
    screening_output: dict = Field(default_factory=dict)
    interview_output: dict = Field(default_factory=dict)

    # Final Result
    final_output: dict = Field(default_factory=dict)
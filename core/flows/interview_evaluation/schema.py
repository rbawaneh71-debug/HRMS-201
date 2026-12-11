from typing import Optional
from pydantic import BaseModel, Field


class InterviewEvaluationState(BaseModel):

    # Database ID
    session_id: Optional[int] = None

    # Job Information
    job_title: str = ""
    job_description: str = ""
    required_skills: str = ""

    # Screening and Interview Information
    screening_report: str = ""
    qa_pairs: str = ""

    # AI Evaluation Result
    evaluation_output: dict = Field(default_factory=dict)
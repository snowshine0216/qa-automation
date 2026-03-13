"""RCA domain Pydantic models for LLM/API boundaries."""

from pydantic import BaseModel, Field
from typing import List


class RCAIssue(BaseModel):
    """Single RCA issue from Jira."""
    key: str = Field(description="Jira issue key")
    latest_status: str = Field(description="Content of Latest Status[Paragraph] field")


class FunctionalityCategory(BaseModel):
    """Category with associated issues."""
    name: str = Field(description="Functionality/feature area name")
    description: str = Field(description="Brief category description")
    issue_keys: List[str] = Field(description="Issue keys in this category")
    common_patterns: List[str] = Field(description="Common patterns identified")


class CategorizationResult(BaseModel):
    """LLM categorization output."""
    categories: List[FunctionalityCategory] = Field(description="Functionality categories")
    summary: str = Field(description="Overall summary of RCA patterns")
    recommendations: List[str] = Field(description="Actionable recommendations")


class EvaluationCheckpoint(BaseModel):
    """Single evaluation checkpoint with score."""
    name: str = Field(description="Checkpoint name")
    score: int = Field(ge=0, le=5, description="Score 0-5")
    justification: str = Field(description="Reasoning for the score")


class EvaluationResult(BaseModel):
    """LLM-as-Judge evaluation output."""
    checkpoints: List[EvaluationCheckpoint] = Field(description="5 evaluation checkpoints")
    total_score: int = Field(description="Total score out of 25")
    overall_assessment: str = Field(description="Overall quality assessment")
